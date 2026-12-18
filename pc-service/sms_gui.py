import json
import os
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPalette, QColor, QAction
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QListWidget, QListWidgetItem, QLabel, QLineEdit, QPushButton,
    QComboBox, QScrollArea, QFrame, QTabWidget
)

import sms_store

CONFIG_DIR = os.path.expanduser("~/.config/phonepchub")
CONFIG_PATH = os.path.join(CONFIG_DIR, "sms_gui_config.json")

ROW_HEIGHT = 64


def load_config():
    os.makedirs(CONFIG_DIR, exist_ok=True)
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH) as f:
                return json.load(f)
        except Exception:
            pass
    return {"theme": "auto"}


def save_config(cfg):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_PATH, "w") as f:
        json.dump(cfg, f)


def apply_theme(app: QApplication, theme: str):
    if theme == "auto":
        app.setPalette(app.style().standardPalette())
        return
    palette = QPalette()
    if theme == "dark":
        palette.setColor(QPalette.Window, QColor(30, 30, 32))
        palette.setColor(QPalette.WindowText, QColor(235, 235, 235))
        palette.setColor(QPalette.Base, QColor(24, 24, 26))
        palette.setColor(QPalette.AlternateBase, QColor(40, 40, 42))
        palette.setColor(QPalette.Text, QColor(235, 235, 235))
        palette.setColor(QPalette.Button, QColor(45, 45, 48))
        palette.setColor(QPalette.ButtonText, QColor(235, 235, 235))
        palette.setColor(QPalette.Highlight, QColor(90, 90, 240))
        palette.setColor(QPalette.HighlightedText, QColor(255, 255, 255))
    else:
        palette.setColor(QPalette.Window, QColor(246, 246, 248))
        palette.setColor(QPalette.WindowText, QColor(20, 20, 20))
        palette.setColor(QPalette.Base, QColor(255, 255, 255))
        palette.setColor(QPalette.AlternateBase, QColor(238, 238, 240))
        palette.setColor(QPalette.Text, QColor(20, 20, 20))
        palette.setColor(QPalette.Button, QColor(235, 235, 237))
        palette.setColor(QPalette.ButtonText, QColor(20, 20, 20))
        palette.setColor(QPalette.Highlight, QColor(0, 122, 255))
        palette.setColor(QPalette.HighlightedText, QColor(255, 255, 255))
    app.setPalette(palette)


class ConversationRow(QWidget):
    def __init__(self, display_name, preview, parent=None):
        super().__init__(parent)
        self.setFixedHeight(ROW_HEIGHT)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.setSpacing(2)

        name_label = QLabel(display_name)
        name_label.setStyleSheet("font-size: 15px; font-weight: 700;")

        preview_label = QLabel(preview)
        preview_label.setStyleSheet("font-size: 12px; color: #888888;")
        preview_label.setMaximumHeight(18)

        layout.addWidget(name_label)
        layout.addWidget(preview_label)
        layout.addStretch()

        self.setStyleSheet("ConversationRow { border-bottom: 1px solid #3a3a3c; }")


class Bubble(QFrame):
    def __init__(self, text, outgoing, parent=None):
        super().__init__(parent)
        label = QLabel(text)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.addWidget(label)
        if outgoing:
            self.setStyleSheet(
                "QFrame { background-color: #0A84FF; border-radius: 14px; } "
                "QLabel { color: white; font-size: 14px; }"
            )
        else:
            self.setStyleSheet(
                "QFrame { background-color: #3A3A3C; border-radius: 14px; } "
                "QLabel { color: white; font-size: 14px; }"
            )
        self.setMaximumWidth(360)


class ConversationView(QWidget):
    def __init__(self):
        super().__init__()
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.inner = QWidget()
        self.inner_layout = QVBoxLayout(self.inner)
        self.inner_layout.addStretch()
        self.scroll.setWidget(self.inner)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.scroll)

    def set_messages(self, rows):
        while self.inner_layout.count() > 1:
            item = self.inner_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for address, body, direction, ts in rows:
            row = QHBoxLayout()
            bubble = Bubble(body, outgoing=(direction == "out"))
            if direction == "out":
                row.addStretch()
                row.addWidget(bubble)
            else:
                row.addWidget(bubble)
                row.addStretch()
            container = QWidget()
            container.setLayout(row)
            self.inner_layout.insertWidget(self.inner_layout.count() - 1, container)

        QTimer.singleShot(50, lambda: self.scroll.verticalScrollBar().setValue(
            self.scroll.verticalScrollBar().maximum()
        ))


class MainWindow(QMainWindow):
    def __init__(self, app: QApplication, config: dict):
        super().__init__()
        self.app = app
        self.config = config
        self.setWindowTitle("Messages")
        self.resize(900, 600)

        self.left_tabs = QTabWidget()
        self.left_tabs.setFixedWidth(260)

        self.conversation_list = QListWidget()
        self.conversation_list.currentItemChanged.connect(self.on_conversation_selected)
        self.left_tabs.addTab(self.conversation_list, "Chats")

        self.contacts_list = QListWidget()
        self.contacts_list.currentItemChanged.connect(self.on_contact_selected)
        self.left_tabs.addTab(self.contacts_list, "Contacts")

        self.conversation_view = ConversationView()

        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("iMessage")
        self.input_field.returnPressed.connect(self.on_send)

        self.sim_selector = QComboBox()
        self.sim_selector.addItem("Default SIM", None)

        send_button = QPushButton("Send")
        send_button.clicked.connect(self.on_send)

        compose_row = QHBoxLayout()
        compose_row.addWidget(self.sim_selector)
        compose_row.addWidget(self.input_field, 1)
        compose_row.addWidget(send_button)

        right_panel = QVBoxLayout()
        right_panel.addWidget(self.conversation_view, 1)
        right_panel.addLayout(compose_row)
        right_container = QWidget()
        right_container.setLayout(right_panel)

        central = QWidget()
        main_layout = QHBoxLayout(central)
        main_layout.addWidget(self.left_tabs)
        main_layout.addWidget(right_container, 1)
        self.setCentralWidget(central)

        self.build_menu()

        self.current_address = None
        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self.refresh_conversations)
        self.refresh_timer.start(1500)
        self.refresh_conversations()
        self.refresh_sims()
        self.refresh_contacts()

    def build_menu(self):
        menu_bar = self.menuBar()
        view_menu = menu_bar.addMenu("View")
        theme_menu = view_menu.addMenu("Theme")
        for theme_name, label in [("light", "Light"), ("dark", "Dark"), ("auto", "Auto (system)")]:
            action = QAction(label, self, checkable=True)
            action.setChecked(self.config.get("theme") == theme_name)
            action.triggered.connect(lambda checked, t=theme_name: self.set_theme(t))
            theme_menu.addAction(action)

    def set_theme(self, theme):
        self.config["theme"] = theme
        save_config(self.config)
        apply_theme(self.app, theme)

    def refresh_sims(self):
        conn = sms_store.get_conn()
        try:
            cur = conn.execute("SELECT subscription_id, display_name, carrier_name FROM sims")
            rows = cur.fetchall()
        finally:
            conn.close()
        self.sim_selector.clear()
        self.sim_selector.addItem("Default SIM", None)
        for sub_id, display_name, carrier_name in rows:
            label = f"{display_name} ({carrier_name})" if carrier_name else display_name
            self.sim_selector.addItem(label, sub_id)

    def refresh_contacts(self):
        self.contacts_list.clear()
        for name, raw_number in sms_store.get_all_contacts():
            item = QListWidgetItem()
            item.setSizeHint((0, ROW_HEIGHT) and None or None)
            self.contacts_list.addItem(item)
            row_widget = ConversationRow(name, raw_number)
            item.setSizeHint(row_widget.sizeHint())
            self.contacts_list.setItemWidget(item, row_widget)
            item.setData(Qt.UserRole, raw_number)

    def refresh_conversations(self):
        conn = sms_store.get_conn()
        try:
            cur = conn.execute("""
                SELECT address, MAX(ts) as last_ts,
                    (SELECT body FROM messages m2 WHERE m2.address = m1.address ORDER BY ts DESC LIMIT 1) as last_body
                FROM messages m1
                GROUP BY address
                ORDER BY last_ts DESC
            """)
            rows = cur.fetchall()
        finally:
            conn.close()

        selected_address = self.current_address
        self.conversation_list.blockSignals(True)
        self.conversation_list.clear()
        select_row = None
        for address, last_ts, last_body in rows:
            display_name = sms_store.get_contact_name(address) or address
            snippet = (last_body or "")[:50]
            item = QListWidgetItem()
            row_widget = ConversationRow(display_name, snippet)
            item.setSizeHint(row_widget.sizeHint())
            item.setData(Qt.UserRole, address)
            self.conversation_list.addItem(item)
            self.conversation_list.setItemWidget(item, row_widget)
            if address == selected_address:
                select_row = item
        if select_row:
            self.conversation_list.setCurrentItem(select_row)
        self.conversation_list.blockSignals(False)

        if self.current_address:
            self.load_conversation(self.current_address)

        self.refresh_sims()

    def on_conversation_selected(self, current, previous):
        if current is None:
            return
        address = current.data(Qt.UserRole)
        self.current_address = address
        self.load_conversation(address)

    def on_contact_selected(self, current, previous):
        if current is None:
            return
        address = current.data(Qt.UserRole)
        self.current_address = address
        self.left_tabs.setCurrentIndex(0)
        self.load_conversation(address)

    def load_conversation(self, address):
        conn = sms_store.get_conn()
        try:
            cur = conn.execute(
                "SELECT address, body, direction, ts FROM messages WHERE address = ? ORDER BY ts ASC",
                (address,),
            )
            rows = cur.fetchall()
        finally:
            conn.close()
        self.conversation_view.set_messages(rows)

    def on_send(self):
        text = self.input_field.text().strip()
        if not text or not self.current_address:
            return
        subscription_id = self.sim_selector.currentData()
        sms_store.queue_outgoing(self.current_address, text, subscription_id)
        self.input_field.clear()
        self.refresh_conversations()


def main():
    sms_store.init_db()
    config = load_config()
    app = QApplication(sys.argv)
    apply_theme(app, config.get("theme", "auto"))
    window = MainWindow(app, config)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
