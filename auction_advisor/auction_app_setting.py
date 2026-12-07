from __future__ import annotations

from one_dragon_qt.services.app_setting.app_setting_provider import AppSettingProvider, SettingType

from .const import APP_ID


class AuctionAppSetting(AppSettingProvider):
    app_id = APP_ID
    setting_type = SettingType.INTERFACE

    @staticmethod
    def get_setting_cls() -> type:
        from .setting_interface import AuctionSettingInterface

        return AuctionSettingInterface
