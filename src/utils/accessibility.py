# src/utils/accessibility.py
"""
Accessibility utilities for Uninsta application.
"""

import logging
import tkinter as tk

logger = logging.getLogger(__name__)


class AccessibilityManager:
    """
    Manages accessibility features such as tab order, focusability,
    and visual focus indicators.
    """

    def __init__(self, root):
        self.root = root
        self.widgets = []
        logger.debug("Accessibility manager initialized")

    def register_widget(self, widget, tab_order=None, aria_role=None, aria_label=None):
        """
        Register a widget for accessibility enhancements without mutating
        its visible label text.
        """
        self.widgets.append({
            'widget': widget,
            'tab_order': tab_order,
            'aria_role': aria_role,
            'aria_label': aria_label,
        })

        focus_target = getattr(widget, 'entry', widget)
        if hasattr(focus_target, 'configure') and not isinstance(focus_target, (tk.Label, tk.Frame)):
            try:
                focus_target.configure(takefocus=1)
            except tk.TclError:
                pass
        elif hasattr(widget, 'configure') and widget.__class__.__name__ == 'ModernButton':
            try:
                widget.configure(takefocus=1)
            except tk.TclError:
                pass

        self._add_focus_indicator(widget if widget.__class__.__name__ == 'SearchEntry' else focus_target)
        logger.debug(f"Registered widget for accessibility: {widget}")

    def _add_focus_indicator(self, widget):
        """Add visual focus indicator to a widget."""
        if isinstance(widget, (tk.Label, tk.Frame)) and widget.__class__.__name__ != 'ModernButton':
            return
        try:
            original_bd = widget.cget('highlightthickness')
        except tk.TclError:
            return

        if original_bd == '' or original_bd is None:
            original_bd = 0

        def on_focus_in(_event):
            try:
                widget.configure(highlightthickness=2, highlightcolor='#4a90e2', highlightbackground='#4a90e2')
            except tk.TclError:
                pass

        def on_focus_out(_event):
            try:
                widget.configure(highlightthickness=original_bd)
            except tk.TclError:
                pass

        widget.bind("<FocusIn>", on_focus_in, add="+")
        widget.bind("<FocusOut>", on_focus_out, add="+")

    def set_tab_order(self):
        """Set forward (<Tab>) and backward (<Shift-Tab>) traversal order."""
        sorted_widgets = sorted(
            [w for w in self.widgets if w['tab_order'] is not None],
            key=lambda x: x['tab_order'],
        )
        if not sorted_widgets:
            return

        count = len(sorted_widgets)
        for i, widget_info in enumerate(sorted_widgets):
            widget = widget_info['widget']
            focus_target = getattr(widget, 'entry', getattr(widget, 'listbox', widget))
            next_info = sorted_widgets[(i + 1) % count]['widget']
            prev_info = sorted_widgets[(i - 1) % count]['widget']
            next_target = getattr(next_info, 'entry', getattr(next_info, 'listbox', next_info))
            prev_target = getattr(prev_info, 'entry', getattr(prev_info, 'listbox', prev_info))

            try:
                focus_target.configure(takefocus=1)
            except tk.TclError:
                pass
            focus_target.bind("<Tab>", lambda e, w=next_target: self._focus_widget(w))
            focus_target.bind("<Shift-Tab>", lambda e, w=prev_target: self._focus_widget(w))
            focus_target.bind("<ISO_Left_Tab>", lambda e, w=prev_target: self._focus_widget(w))

        logger.debug("Tab order set for registered widgets")

    def _focus_widget(self, target_widget):
        target_widget.focus_set()
        return "break"

    def make_screen_reader_friendly(self):
        """Keep widget labels intact without spawning hover tooltip popups."""
        logger.debug("Applied screen reader friendly settings")


def setup_accessibility(root, main_window):
    """Set up accessibility features for the application."""
    accessibility_manager = AccessibilityManager(root)

    if hasattr(main_window, 'search_entry'):
        accessibility_manager.register_widget(
            main_window.search_entry,
            tab_order=1,
            aria_role="searchbox",
            aria_label="Search for applications",
        )

    app_list_widget = getattr(main_window, 'app_tree', getattr(main_window, 'app_listbox', None))
    if app_list_widget is not None:
        accessibility_manager.register_widget(
            app_list_widget,
            tab_order=2,
            aria_role="listbox",
            aria_label="List of installed applications",
        )

    if hasattr(main_window, 'uninstall_button'):
        accessibility_manager.register_widget(
            main_window.uninstall_button,
            tab_order=3,
            aria_role="button",
            aria_label="Remove selected program",
        )

    if hasattr(main_window, 'refresh_button'):
        accessibility_manager.register_widget(
            main_window.refresh_button,
            tab_order=4,
            aria_role="button",
            aria_label="Refresh application list",
        )

    if hasattr(main_window, 'about_button'):
        accessibility_manager.register_widget(
            main_window.about_button,
            tab_order=5,
            aria_role="button",
            aria_label="About Uninsta",
        )

    accessibility_manager.set_tab_order()
    accessibility_manager.make_screen_reader_friendly()
    logger.info("Accessibility features have been set up")
    return accessibility_manager
