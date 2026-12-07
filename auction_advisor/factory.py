from __future__ import annotations

from typing import TYPE_CHECKING

from one_dragon.base.operation.application.application_config import ApplicationConfig
from one_dragon.base.operation.application.application_factory import ApplicationFactory

from . import const
from .app import AuctionAdvisorApp

if TYPE_CHECKING:
    from zzz_od.context.zzz_context import ZContext


class AuctionAdvisorFactory(ApplicationFactory):
    def __init__(self, ctx: ZContext) -> None:
        super().__init__(const)
        self.ctx: ZContext = ctx

    def create_application(self, instance_idx: int, group_id: str) -> AuctionAdvisorApp:
        return AuctionAdvisorApp(self.ctx, self.data_dir)

    def create_config(self, instance_idx: int, group_id: str) -> ApplicationConfig:
        return ApplicationConfig(const.APP_ID, instance_idx, group_id)
