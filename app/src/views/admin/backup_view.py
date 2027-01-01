from nicegui import events, ui

from src.services.backup import BackupService


class BackupView:

    def __init__(self):
        self.service = BackupService()

        with ui.column().classes("w-full h-full pl-4"):
            ui.button("Backup", on_click=self._on_backup)
            with ui.card():
                ui.label("Restore")
                ui.upload(on_upload=self._on_restore).props("accept=.json")

    async def _on_backup(self):
        ui.download.content(await self.service.backup(), filename="backup.json")

    async def _on_restore(self, e: events.UploadEventArguments):
        await self.service.restore(await e.file.text(), truncate=True)
