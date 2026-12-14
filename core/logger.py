"""Hệ thống logging tập trung cho TCG Card Shop Simulator V4.0."""
import logging
import sys
from datetime import datetime
from pathlib import Path

# Tạo thư mục logs nếu chưa tồn tại
LOGS_DIR = Path("logs")
LOGS_DIR.mkdir(exist_ok=True)

# Log file với timestamp
LOG_FILE = LOGS_DIR / f"tcg_shop_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

# Formatter cho log messages
LOG_FORMAT = "[%(asctime)s] %(levelname)-8s [%(name)s] %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def setup_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    """
    Tạo logger với cả file và console handlers.
    
    Args:
        name: Tên logger (thường là __name__ của module)
        level: Mức độ logging (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    
    Returns:
        Logger instance đã cấu hình
    """
    logger = logging.getLogger(name)
    
    # Tránh add handlers trùng lặp
    if logger.handlers:
        return logger
    
    logger.setLevel(level)
    formatter = logging.Formatter(LOG_FORMAT, DATE_FORMAT)
    
    # File handler - ghi tất cả vào file
    try:
        file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except Exception as e:
        print(f"⚠️ Không thể tạo file log: {e}")
    
    # Console handler - chỉ hiện INFO trở lên
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    return logger


# Main game logger
game_logger = setup_logger("TCGShop", logging.DEBUG)


def log_asset_error(asset_path: str, error: Exception, fallback: str = ""):
    """Log lỗi khi load asset và fallback được sử dụng."""
    game_logger.error(f"❌ Lỗi load asset '{asset_path}': {error}")
    if fallback:
        game_logger.info(f"   → Sử dụng fallback: {fallback}")


def log_save_error(operation: str, error: Exception):
    """Log lỗi liên quan đến save/load game."""
    game_logger.error(f"❌ Lỗi {operation}: {error}")
    game_logger.debug(f"   Stack trace:", exc_info=True)


def log_shader_error(shader_name: str, error: Exception):
    """Log lỗi compile/load shader."""
    game_logger.error(f"❌ Shader '{shader_name}' failed: {error}")
    game_logger.info(f"   → Fallback to basic shader")


def log_npc_warning(npc_id: str, issue: str):
    """Log cảnh báo về NPC behavior."""
    game_logger.warning(f"⚠️ NPC {npc_id}: {issue}")


def log_transaction(amount: float, description: str):
    """Log giao dịch tài chính."""
    game_logger.info(f"💰 Transaction: ${amount:.2f} - {description}")


def log_game_event(event: str, details: str = ""):
    """Log sự kiện game quan trọng."""
    msg = f"🎮 {event}"
    if details:
        msg += f" | {details}"
    game_logger.info(msg)


def log_performance(metric: str, value: float, unit: str = ""):
    """Log metrics hiệu năng."""
    game_logger.debug(f"📊 {metric}: {value:.2f} {unit}")


# Cleanup old log files (giữ 10 file gần nhất)
def cleanup_old_logs(keep_count: int = 10):
    """Xóa log files cũ, chỉ giữ lại N files gần nhất."""
    try:
        log_files = sorted(LOGS_DIR.glob("tcg_shop_*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old_log in log_files[keep_count:]:
            old_log.unlink()
            game_logger.debug(f"🗑️ Deleted old log: {old_log.name}")
    except Exception as e:
        game_logger.warning(f"⚠️ Không thể cleanup logs: {e}")


# Cleanup khi khởi động
try:
    cleanup_old_logs(10)
except Exception:
    pass


# Example usage khi import module:
if __name__ == "__main__":
    game_logger.info("=" * 60)
    game_logger.info("TCG Card Shop Simulator V4.0 - Logger Test")
    game_logger.info("=" * 60)
    
    log_game_event("Game Started", "Version 4.0")
    log_asset_error("test_model.glb", FileNotFoundError("File not found"), "cube")
    log_transaction(50.0, "Sold 2x Basic Packs")
    log_performance("FPS", 59.8)
    
    game_logger.info("Logger test completed!")
