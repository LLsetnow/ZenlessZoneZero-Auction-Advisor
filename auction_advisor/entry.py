from __future__ import annotations

from typing import TYPE_CHECKING

from one_dragon.base.geometry.point import Point
from one_dragon.base.geometry.rectangle import Rect
from one_dragon.base.operation.operation_edge import node_from
from one_dragon.base.operation.operation_node import operation_node
from one_dragon.utils import str_utils
from one_dragon.utils.i18_utils import gt
from one_dragon.utils.log_utils import log
from zzz_od.operation.back_to_normal_world import BackToNormalWorld
from zzz_od.operation.compendium.compendium_choose_category import CompendiumChooseCategory
from zzz_od.operation.transport import Transport
from zzz_od.operation.zzz_operation import ZOperation

if TYPE_CHECKING:
    from collections.abc import Sequence

    from one_dragon.base.matcher.ocr.ocr_match_result import OcrMatchResult
    from one_dragon.base.operation.operation_round_result import OperationRoundResult
    from zzz_od.context.zzz_context import ZContext

    from .reader import ScreenReader


COMPENDIUM_TABS: tuple[str, ...] = ('目标', '日常', '训练', '作战', '战术')
COMBAT_TAB_RECT: Rect = Rect(1265, 130, 1455, 225)
COMBAT_CATEGORIES: tuple[str, ...] = ('周期征讨', '零号空洞', '式舆防卫战', '危局强袭战', '临界推演')
OPEN_COMBAT_SECONDS: float = 25.0
OPEN_CLICK_LIMIT: int = 3


def count_compendium_tabs(results: Sequence[OcrMatchResult]) -> int:
    names = {gt(name, 'game') for name in COMPENDIUM_TABS}
    return len({
        text
        for text in (str_utils.remove_whitespace(item.data) for item in results)
        if text in names
    })


def find_combat_tab(results: Sequence[OcrMatchResult]) -> Point | None:
    target = gt('作战', 'game')
    rect = COMBAT_TAB_RECT
    for item in results:
        center = item.center
        if (
            str_utils.remove_whitespace(item.data) == target
            and rect.x1 <= center.x <= rect.x2
            and rect.y1 <= center.y <= rect.y2
        ):
            return center
    return None


def is_combat_category_list(results: Sequence[OcrMatchResult]) -> bool:
    names = [gt(name, 'game') for name in COMBAT_CATEGORIES]
    return any(
        name in str_utils.remove_whitespace(item.data)
        for item in results
        for name in names
    )


def is_combat_page(tabs: Sequence[OcrMatchResult], categories: Sequence[OcrMatchResult]) -> bool:
    return count_compendium_tabs(tabs) >= 2 and is_combat_category_list(categories)


class EnterAuctionEvent(ZOperation):
    """参考贝果计划入场流程：从任意页面自动返回大世界，经由快捷手册→作战→周期征讨→迷宫诡域进入拍卖活动页。"""

    def __init__(self, ctx: ZContext, reader: ScreenReader) -> None:
        super().__init__(ctx, op_name='进入拍卖活动页面', timeout_seconds=150)
        self.reader = reader
        self.open_clicks: int = 0
        self.tab_clicks: int = 0
        self.scroll_count: int = 0
        self.go_clicked: bool = False

    def handle_init(self) -> None:
        super().handle_init()
        self.open_clicks = 0
        self.tab_clicks = 0
        self.scroll_count = 0
        self.go_clicked = False

    def _in_auction_screen(self) -> bool:
        if self.last_screenshot is None:
            return False
        try:
            return self.reader.read(self.last_screenshot)['phase'] != 'UNCERTAIN'
        except ValueError:
            return False

    def _ocr_compendium(self, area_name: str) -> list[OcrMatchResult]:
        area = self.ctx.screen_loader.get_area('快捷手册', area_name)
        if area is None or self.last_screenshot is None:
            return []
        return self.ctx.ocr_service.get_ocr_result_list(image=self.last_screenshot, rect=area.rect)

    def _at_compendium(self) -> bool:
        return count_compendium_tabs(self._ocr_compendium('TAB列表')) >= 2

    def _at_combat_tab(self) -> bool:
        return is_combat_page(self._ocr_compendium('TAB列表'), self._ocr_compendium('分类列表'))

    @operation_node(name='检测当前页面', is_start_node=True, timeout_seconds=15)
    def check_current_page(self) -> OperationRoundResult:
        if self._in_auction_screen():
            return self.round_success('已在拍卖活动页面')
        if self._at_compendium():
            return self.round_success('已在快捷手册')
        current = self.check_and_update_current_screen(self.last_screenshot)
        if current == '大世界-普通':
            return self.round_success('已在大世界')
        return self.round_success('需要返回大世界')

    @node_from(from_name='检测当前页面', status='需要返回大世界')
    @operation_node(name='返回大世界', screenshot_before_round=False)
    def back_to_normal_world(self) -> OperationRoundResult:
        op = BackToNormalWorld(self.ctx, ensure_normal_world=True, timeout_seconds=45)
        result = op.execute()
        if not result.success:
            return self.round_by_op_result(result)
        self.screenshot()
        current = self.check_and_update_current_screen(self.last_screenshot)
        if current != '大世界-普通':
            log.info('拍卖大亨入场：当前画面为 %s，传送至录像店房间以打开快捷手册', current)
            transport = Transport(self.ctx, '录像店', '房间')
            transport.timeout_seconds = 60
            return self.round_by_op_result(transport.execute())
        return self.round_success('已返回大世界')

    @node_from(from_name='检测当前页面', status='已在大世界')
    @node_from(from_name='检测当前页面', status='已在快捷手册')
    @node_from(from_name='返回大世界')
    @operation_node(name='打开快捷手册作战页', timeout_seconds=35)
    def open_combat(self) -> OperationRoundResult:
        if self._in_auction_screen():
            return self.round_success('已在拍卖活动页面')
        tabs = self._ocr_compendium('TAB列表')
        in_compendium = count_compendium_tabs(tabs) >= 2
        if in_compendium and is_combat_category_list(self._ocr_compendium('分类列表')):
            return self.round_success('已在快捷手册作战页')
        if in_compendium:
            point = find_combat_tab(tabs)
            if point is None:
                status = '未找到作战页签'
            elif self.tab_clicks >= OPEN_CLICK_LIMIT:
                status = '点击作战页签后未见作战页分类'
            elif self.ctx.controller.click(point):
                self.tab_clicks += 1
                return self.round_wait('已点击作战页签', wait=1)
            else:
                status = '点击作战页签失败'
        else:
            area = self.ctx.screen_loader.get_area('大世界-普通', '快捷手册')
            if area is not None and self.open_clicks < OPEN_CLICK_LIMIT:
                res = self.round_by_find_and_click_area(self.last_screenshot, '大世界-普通', '快捷手册', pre_delay=0)
                if res.is_success:
                    self.open_clicks += 1
                    return self.round_wait('已点击快捷手册按钮', wait=2)
                status = res.status or '未识别到快捷手册按钮'
            else:
                status = '未能打开快捷手册'
        if self.operation_usage_time >= OPEN_COMBAT_SECONDS:
            return self.round_fail(f'{status}，请手动进入拍卖活动页后重试')
        return self.round_wait(status, wait=0.5)

    @node_from(from_name='打开快捷手册作战页', status='已在快捷手册作战页')
    @operation_node(name='选择周期征讨', screenshot_before_round=False)
    def choose_category(self) -> OperationRoundResult:
        op = CompendiumChooseCategory(self.ctx, '周期征讨')
        op.timeout_seconds = 15
        return self.round_by_op_result(op.execute())

    @node_from(from_name='选择周期征讨')
    @operation_node(name='前往迷宫诡域活动页', timeout_seconds=35)
    def open_auction_hub(self) -> OperationRoundResult:
        if self._in_auction_screen():
            return self.round_success('已进入拍卖活动页面')
        if self.go_clicked:
            return self.round_wait('已点击迷宫诡域前往，等待活动页面加载', wait=0.8)
        if not self._at_combat_tab():
            return self.round_wait('等待快捷手册作战页稳定', wait=0.5)

        titles_area = self.ctx.screen_loader.get_area('快捷手册', '副本列表')
        buttons_area = self.ctx.screen_loader.get_area('快捷手册', '前往列表')
        if titles_area is None or buttons_area is None:
            return self.round_fail('缺少快捷手册副本或前往列表区域')

        titles = self.ctx.ocr_service.get_ocr_result_list(image=self.last_screenshot, rect=titles_area.rect)
        target_title = gt('迷宫诡域', 'game')
        target = next(
            (item for item in titles if str_utils.remove_whitespace(item.data).startswith(target_title)),
            None,
        )
        if target is None:
            if self.scroll_count >= 5:
                return self.round_fail('快捷手册周期征讨中未找到迷宫诡域入口')
            self.scroll_count += 1
            start = titles_area.center
            self.ctx.controller.drag_to(start=start, end=start + Point(0, 300))
            return self.round_wait('向上拖动查找迷宫诡域卡片', wait=0.5)

        buttons = self.ctx.ocr_service.get_ocr_result_list(image=self.last_screenshot, rect=buttons_area.rect)
        candidates = [
            item for item in buttons
            if str_utils.remove_whitespace(item.data) == gt('前往', 'game')
            and 0 < item.center.y - target.center.y <= 150
        ]
        if len(candidates) != 1:
            return self.round_fail('无法确认迷宫诡域卡片的前往按钮')
        if not self.ctx.controller.click(candidates[0].center):
            return self.round_retry('点击迷宫诡域前往失败', wait=0.5)
        self.go_clicked = True
        return self.round_wait('已点击迷宫诡域前往，等待活动页面加载', wait=1.0)
