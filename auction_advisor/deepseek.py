from __future__ import annotations

import json
import os
from getpass import getpass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

import requests

from .advice import best_category_gain, bid_basis_text, can_take_clue, result


MODEL = 'deepseek-flash'
URL = 'https://api.deepseek.com/chat/completions'


class ModelError(Exception):
    pass


def key_path() -> Path | None:
    app_data = os.environ.get('LOCALAPPDATA')
    return Path(app_data) / 'AuctionAdvisor' / 'deepseek.dpapi' if app_data else None


def load_key() -> str | None:
    env_key = os.environ.get('DEEPSEEK_API_KEY', '').strip()
    if env_key:
        return env_key
    path = key_path()
    if path is None or not path.is_file():
        return None
    try:
        import win32crypt

        return win32crypt.CryptUnprotectData(path.read_bytes(), None, None, None, 1)[1].decode().strip() or None
    except Exception:
        # 不输出系统或第三方异常的具体内容，避免将凭据写入日志。
        return None


def request_advice(snapshot: dict[str, Any], key: str, prompt: str) -> dict[str, Any]:
    payload = {'model': MODEL, 'thinking': {'type': 'disabled'}, 'response_format': {'type': 'json_object'},
               'max_tokens': 450, 'stream': False, 'messages': [
                   {'role': 'system', 'content': prompt},
                   {'role': 'user', 'content': json.dumps(snapshot, ensure_ascii=False, separators=(',', ':'))},
               ]}
    try:
        with requests.Session() as session:
            session.trust_env = False
            response = session.post(URL, headers={'Authorization': f'Bearer {key}'}, json=payload,
                                    timeout=(2.5, 7), allow_redirects=False)
            if response.status_code != 200:
                raise ModelError(f'DeepSeek HTTP {response.status_code}')
            choice = response.json()['choices'][0]
            if choice['finish_reason'] != 'stop':
                raise ModelError('DeepSeek 回复未完整结束')
            output = json.loads(choice['message']['content'])
    except requests.Timeout:
        raise ModelError('DeepSeek 请求超时') from None
    except requests.RequestException:
        raise ModelError('DeepSeek 连接失败') from None
    except (ValueError, KeyError, TypeError, IndexError):
        raise ModelError('DeepSeek 回复不是有效 JSON') from None
    if not isinstance(output, dict):
        raise ModelError('DeepSeek 回复不是 JSON 对象')
    return output


def checked_advice(raw: dict[str, Any], sent_id: str, snapshot: dict[str, Any]) -> dict[str, Any] | None:
    """把模型建议重新约束到当前画面允许的操作和本地估值。"""
    shape = result(snapshot, 'WAIT', '')
    action = raw.get('action')
    if set(raw) != set(shape) or type(raw.get('schema_version')) is not int or raw['schema_version'] != 1:
        return None
    if raw['request_id'] != sent_id or raw['phase'] != snapshot['phase'] or action not in snapshot['allowed_actions']:
        return None
    if snapshot['phase'] == 'CLUE_PURCHASE' and 'BUY_CLUE' in snapshot['allowed_actions'] and action != 'BUY_CLUE':
        return None
    if raw['confidence'] not in ('low', 'medium', 'high') or not isinstance(raw['reason'], str):
        return None
    reason = ' '.join(raw['reason'].split()).strip()
    if not 0 < len(reason) <= 90 or not isinstance(raw['missing'], list):
        return None
    if any(not isinstance(field, str) or len(field) > 96 for field in raw['missing']) or len(raw['missing']) > 12:
        return None
    value, cap, slot = raw['amount'], raw['max_amount'], raw['clue_slot']
    if any(x is not None and (type(x) is not int or x < 0) for x in (value, cap, slot)):
        return None
    gain_floor = 0.0
    if 'miyabi' in snapshot:
        for clue_action, field in (('BUY_CLUE', 'price'), ('BID_CLUE', 'next_bid')):
            if clue_action in snapshot['allowed_actions']:
                gain_floor = best_category_gain(snapshot, field)
                if gain_floor and action != clue_action:
                    return None
                break
    if action in ('BUY_CLUE', 'BID_CLUE'):
        card = next((c for c in snapshot['clue_candidates'] if c['slot'] == slot and c['available']), None)
        field = 'price' if action == 'BUY_CLUE' else 'next_bid'
        max_clue = min(snapshot['balance'], snapshot['limits']['max_clue_bid'], card.get('clue_cap', 0)) if card else 0
        if not card or value is None or value != card[field] or value > max_clue:
            return None
        if 'miyabi' in snapshot and (not can_take_clue(snapshot, card, field) or card.get('category_gain', 0.0) < gain_floor):
            return None
        if card.get('information_score') == 0 and any(
            option.get('information_score', 0) > 0 and option['available'] and option.get(field) is not None
            and option[field] <= min(snapshot['balance'], option['clue_cap']) for option in snapshot['clue_candidates']
        ):
            return None
        if action == 'BUY_CLUE' and cap is not None or action == 'BID_CLUE' and (cap is None or not value <= cap <= max_clue):
            return None
    elif action == 'BID_FINAL':
        legal = snapshot['final_auction']['legal_bids']
        one_shot = snapshot.get('final_bid_strategy') == 'one_shot'
        if slot is not None or cap not in legal or (not one_shot and (value not in legal or value > cap)):
            return None
        if one_shot:
            value = cap = legal[-1]
            reason = bid_basis_text(snapshot) + '上限一口价，被超出则停止追价。'
    elif action == 'EARLY_AUCTION':
        if slot is not None or cap is not None or value != snapshot['early_auction']['fee']:
            return None
    elif any(x is not None for x in (value, cap, slot)):
        return None
    # 估值统一取本地经核对的统计。模型文字只作为简短理由显示。
    return result(snapshot, action, reason, slot=slot, value=value, cap=cap,
                  confidence=raw['confidence'], missing=raw['missing'])


def save_key(key: str) -> None:
    import win32crypt

    path = key_path()
    if path is None:
        raise OSError('找不到 Windows 本机应用数据目录')
    key = key.strip()
    if not key or not key.isascii() or any(not 33 <= ord(ch) <= 126 for ch in key):
        raise ValueError('请输入有效的 API Key')
    try:
        encrypted = win32crypt.CryptProtectData(key.encode(), 'AuctionAdvisor DeepSeek', None, None, None, 1)
    except Exception:
        raise OSError('无法加密 DeepSeek API Key') from None
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(encrypted)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def configure_key() -> None:
    try:
        save_key(getpass('DeepSeek API 密钥（输入不会回显）：'))
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from None
    print('DeepSeek 密钥已保存至 Windows 当前用户的加密配置。')


if __name__ == '__main__':
    configure_key()
