"""Dialog xác nhận cho các hành động quan trọng (New Game, Quit, etc.)."""
from ursina import Button, Entity, Quad, Text, camera, color, destroy, mouse

from ui.theme import C_AMBER, C_BG, C_BORDER, C_CARD, C_GOLD, C_RED, C_TEXT


class ConfirmDialog(Entity):
    """
    Dialog modal xác nhận với title, message và 2 nút Yes/No.
    Tự động block input và chặn click through.
    """
    
    def __init__(self, title: str, message: str, on_confirm, on_cancel=None):
        super().__init__(parent=camera.ui, z=-100, enabled=False)
        
        self.on_confirm = on_confirm
        self.on_cancel = on_cancel or (lambda: None)
        
        # Overlay tối phía sau (block input)
        self.overlay = Entity(
            parent=self,
            model="quad",
            scale=(999, 999),
            color=color.rgba32(0, 0, 0, 180),
            z=1,
        )
        self.overlay.on_click = lambda: None  # Block click through
        
        # Dialog panel
        self.panel = Entity(
            parent=self,
            model=Quad(radius=0.12),
            scale=(0.52, 0.32),
            color=C_BG,
            z=0,
        )
        
        # Border
        Entity(
            parent=self.panel,
            model=Quad(radius=0.12),
            scale=(1.012, 1.08),
            color=C_BORDER,
            z=0.01,
        )
        
        # Title
        Text(
            parent=self.panel,
            text=title,
            position=(0, 0.12, -0.02),
            origin=(0, 0),
            scale=1.05,
            color=C_GOLD,
        )
        
        # Message (có thể nhiều dòng)
        Text(
            parent=self.panel,
            text=message,
            position=(0, 0.02, -0.02),
            origin=(0, 0),
            scale=0.78,
            color=C_TEXT,
        )
        
        # Buttons
        btn_yes = Button(
            parent=self.panel,
            model=Quad(radius=0.14),
            text="✓ Có",
            position=(-0.14, -0.10, -0.02),
            scale=(0.18, 0.055),
            color=color.rgba32(185, 28, 28, 235),
            highlight_color=color.rgba32(220, 38, 38, 245),
            text_color=color.white,
            text_size=0.75,
            on_click=self._on_yes_click,
        )
        
        btn_no = Button(
            parent=self.panel,
            model=Quad(radius=0.14),
            text="✗ Không",
            position=(0.14, -0.10, -0.02),
            scale=(0.18, 0.055),
            color=C_CARD,
            highlight_color=color.rgba32(48, 68, 102, 245),
            text_color=C_TEXT,
            text_size=0.75,
            on_click=self._on_no_click,
        )
    
    def show(self):
        """Hiển thị dialog và lock mouse."""
        self.enabled = True
        try:
            mouse.locked = False
        except Exception:
            pass
    
    def close(self):
        """Đóng dialog."""
        self.enabled = False
        destroy(self, delay=0.1)
    
    def _on_yes_click(self):
        """User xác nhận."""
        self.on_confirm()
        self.close()
    
    def _on_no_click(self):
        """User hủy."""
        self.on_cancel()
        self.close()


# Helper function để tạo nhanh confirm dialog
def show_confirm(title: str, message: str, on_confirm, on_cancel=None):
    """
    Tạo và hiển thị confirm dialog.
    
    Example:
        show_confirm(
            "New Game?", 
            "Bạn có chắc muốn bắt đầu game mới?\\nTiến trình hiện tại sẽ bị mất!",
            on_confirm=lambda: start_new_game(),
            on_cancel=lambda: print("Cancelled")
        )
    """
    dialog = ConfirmDialog(title, message, on_confirm, on_cancel)
    dialog.show()
    return dialog
