"""Re-export các màn hình UI để giữ tương thích import cũ."""
from ui.album_ui import AlbumUI
from ui.computer_ui import ComputerUI
from ui.end_day_ui import EndDayUI
from ui.pack_ui import PackOpeningUI

__all__ = ["AlbumUI", "ComputerUI", "EndDayUI", "PackOpeningUI"]
