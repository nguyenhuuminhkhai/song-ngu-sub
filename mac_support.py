"""Phần riêng cho macOS (dùng PyObjC: pip install pyobjc-framework-Cocoa).

Mọi hàm đều im lặng bỏ qua nếu không chạy trên macOS hoặc thiếu PyObjC.
"""
import sys

IS_MAC = sys.platform == "darwin"


def hide_dock_icon():
    """App chỉ nằm trên thanh menu, không hiện ở Dock / Cmd+Tab."""
    if not IS_MAC:
        return
    try:
        from AppKit import NSApplication, NSApplicationActivationPolicyAccessory
        NSApplication.sharedApplication().setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    except Exception:  # noqa: BLE001
        pass


def float_everywhere(widget):
    """Cho khung phụ đề nổi trên mọi cửa sổ, ở mọi Space, kể cả trên app đang toàn màn hình.

    Gọi lại sau mỗi lần widget.show(), vì Qt có thể tạo lại cửa sổ gốc (NSWindow).
    """
    if not IS_MAC:
        return
    try:
        import objc
        from AppKit import (NSStatusWindowLevel, NSWindowCollectionBehaviorCanJoinAllSpaces,
                            NSWindowCollectionBehaviorFullScreenAuxiliary,
                            NSWindowCollectionBehaviorIgnoresCycle,
                            NSWindowCollectionBehaviorStationary)
        view = objc.objc_object(c_void_p=int(widget.winId()))
        window = view.window()
        if window is None:
            return
        window.setLevel_(NSStatusWindowLevel)
        window.setCollectionBehavior_(NSWindowCollectionBehaviorCanJoinAllSpaces
                                      | NSWindowCollectionBehaviorFullScreenAuxiliary
                                      | NSWindowCollectionBehaviorStationary
                                      | NSWindowCollectionBehaviorIgnoresCycle)
        window.setHidesOnDeactivate_(False)
        window.setCanHide_(False)
    except Exception:  # noqa: BLE001
        pass
