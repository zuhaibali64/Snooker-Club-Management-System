"""snooker_pyqt.py
PyQt5 Snooker Club Manager (4 tables) — Frame & Century billing
Save daily sessions to records_YYYY-MM-DD.txt

"""

import os
import sys
import csv
import time
from datetime import datetime
from typing import Optional
from PyQt5.QtWidgets import QGraphicsDropShadowEffect
from PyQt5.QtWidgets import QInputDialog
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QGridLayout, QMainWindow, QFrame, QSpinBox, QLineEdit, QGroupBox, QMenuBar,
    QAction, QDialog, QFormLayout, QDialogButtonBox, QMessageBox
)
from PyQt5.QtWidgets import QMessageBox
from PyQt5.QtGui import QIcon
csv.register_dialect('excel_clean', delimiter=',', lineterminator='\n')


# Model: TableSession
class TableSession:
    def __init__(self, table_id: int):
        self.table_id = table_id
        self.start_ts: Optional[float] = None
        self.elapsed: int = 0  # seconds accumulated when paused
        self.running: bool = False

        # billing defaults
        self.rate_per_minute: float = 10.0
        self.frame_price: float = 150.0
        self.century_multiplier: float = 2.0

        # selected billing type: "Frame" or "Century" or None
        self.billing_mode: Optional[str] = None

    def start(self):
        if not self.running:
            self.start_ts = time.time()
            self.start_time_str = datetime.now().strftime("%H:%M:%S")   # <-- ADD THIS
            self.running = True

    def pause(self):
        if self.running:
            now = time.time()
            self.elapsed += int(now - (self.start_ts or now))
            self.start_ts = None
            self.running = False

    def total_seconds(self) -> int:
        if self.running and self.start_ts:
            return self.elapsed + int(time.time() - self.start_ts)
        return self.elapsed

    def calculate_amount(self) -> float:
        if self.billing_mode == "Frame":
            return float(self.frame_price)
        elif self.billing_mode == "Century":
            mins = self.total_seconds() / 60.0
            return round(mins * self.rate_per_minute * self.century_multiplier, 2)
        else:
            return 0.0

    def cancel_and_reset(self) -> dict:
        # stop timer if running
        if self.running:
            self.pause()

        summary = {
            "table": self.table_id,
            "seconds": self.total_seconds(),
            "billing": self.billing_mode or "None",
            "amount": self.calculate_amount(),
            "timestamp": datetime.now().isoformat(timespec='seconds')
        }

        # reset internal session state
        self.start_ts = None
        self.elapsed = 0
        self.running = False
        self.billing_mode = None

        return summary


# GUI: TableCard (visual table)
class TableCard(QGroupBox):
    def __init__(self, session: TableSession, parent=None):
        super().__init__(parent)
        self.session = session
        self.setObjectName("tableCard")
        self.setStyleSheet(self._card_stylesheet())

        # Table name
        self.name_label = QLabel(f"Table {session.table_id}")
        self.name_label.setAlignment(Qt.AlignCenter)
        self.name_label.setFont(QFont("Helvetica", 18, QFont.Bold))
        main = QVBoxLayout()
        main.setSpacing(8)
        main.setContentsMargins(12, 12, 12, 12)
        main.addWidget(self.name_label)

        # Timer label
        self.time_label = QLabel("00:00:00")
        self.time_label.setAlignment(Qt.AlignCenter)
        self.time_label.setFont(QFont("Helvetica", 20, QFont.Bold))
        main.addWidget(self.time_label)

        # Amount label
        self.amount_label = QLabel("")
        self.amount_label.setAlignment(Qt.AlignCenter)
        self.amount_label.setFont(QFont("Arial", 12))
        main.addWidget(self.amount_label)

        # Initial buttons: Frame / Century
        self.frame_btn = QPushButton("Frame")
        self.frame_btn.setObjectName("frameBtn")
        self.frame_btn.clicked.connect(lambda: self.start_session("Frame"))

        self.century_btn = QPushButton("Century")
        self.century_btn.setObjectName("centuryBtn")
        self.century_btn.clicked.connect(lambda: self.start_session("Century"))

        btn_row = QHBoxLayout()
        btn_row.addWidget(self.frame_btn)
        btn_row.addWidget(self.century_btn)
        main.addLayout(btn_row)

        # Pause button (hidden initially)
        self.pause_btn = QPushButton("⏸ Pause")
        self.pause_btn.setObjectName("pauseBtn")
        self.pause_btn.clicked.connect(self.pause_clicked)
        self.pause_btn.hide()
        main.addWidget(self.pause_btn)

        # Save button (hidden initially)
        self.save_btn = QPushButton("💾 Save")
        self.save_btn.setObjectName("saveBtn")
        self.save_btn.clicked.connect(self.save_record_clicked)
        self.save_btn.hide()
        main.addWidget(self.save_btn)

        self.setLayout(main)

        # Timer update
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self.refresh_ui)
        self._timer.start()

    def _card_stylesheet(self) -> str:
        return """
        QGroupBox#tableCard {
            background-color: qlineargradient(spread:pad, x1:0, y1:0, x2:1, y2:1,
            stop:0 #1b6b2a, stop:1 #2aa653);
            color: white;
            border: 15px solid qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 #8B4513, stop:1 #5C3317);
            border-radius: 16px;
            padding: 8px;
            box-shadow: 3px 3px 10px rgba(0,0,0,0.4);
        }
        QPushButton { font-weight: bold; padding:6px; border-radius:6px; }
        QPushButton#frameBtn, QPushButton#centuryBtn { background-color:#ffffff33; color:black; }
        QPushButton#frameBtn:hover, QPushButton#centuryBtn:hover { background-color:#ffffff55; }
        QPushButton#pauseBtn { background-color:#f1c40f; color:black; }
        QPushButton#saveBtn { background-color:#2ecc71; color:black; }
        """

    def start_session(self, mode):
        self.session.billing_mode = mode

        
        if mode == "Frame":
            # Prompt frame price (default 100)
            frame_price, ok_frame = QInputDialog.getDouble(
                self, "Frame Price", "Enter Frame Price:", value=100.0, min=0, decimals=2
            )
            if not ok_frame:
                return
            self.session.frame_price = frame_price

            # Prompt player names
            text1, ok1 = QInputDialog.getText(self, "Player Name", "Enter Player 1 Name:")
            if not ok1 or not text1.strip():
                return

            text2, ok2 = QInputDialog.getText(self, "Player Name", "Enter Player 2 Name:")
            if not ok2 or not text2.strip():
                return
            self.session.player1 = text1.strip()
            self.session.player2 = text2.strip()
            
        elif mode == "Century":
            # Prompt per-minute rate (default 5)
            rate, ok_rate = QInputDialog.getDouble(
                self, "Per Minute Rate", "Enter rate per minute:", value=5.0, min=0, decimals=2
            )
            if not ok_rate:
                return
            self.session.rate_per_minute = rate

            # Ask for players
            text1, ok1 = QInputDialog.getText(self, "Player Name", "Enter Player 1 Name:")
            if not ok1 or not text1.strip():
                return

            text2, ok2 = QInputDialog.getText(self, "Player Name", "Enter Player 2 Name:")
            if not ok2 or not text2.strip():
                return

            self.session.player1 = text1.strip()
            self.session.player2 = text2.strip()

        # Start the session
        self.session.start()

        # Hide Frame/Century buttons, show Pause
        self.frame_btn.hide()
        self.century_btn.hide()
        self.pause_btn.show()

        if hasattr(self.parent(), "update_close_button"):
            self.parent().update_close_button()



    def pause_clicked(self):
        self.session.pause()
        amount = self.session.calculate_amount()
        self.amount_label.setText(f"Final Amount: {amount:.2f}")
        # Hide pause, show save
        self.pause_btn.hide()
        self.save_btn.show()
    
        if hasattr(self.parent(), "update_close_button"):
            self.parent().update_close_button()

    def refresh_ui(self):
        if self.session.running:
            secs = self.session.total_seconds()
            self.time_label.setText(self._format_s(secs))

    @staticmethod
    def _format_s(total_seconds: int) -> str:
        h = total_seconds // 3600
        m = (total_seconds % 3600) // 60
        s = total_seconds % 60
        return f"{h:02d}:{m:02d}:{s:02d}"

    def save_record_clicked(self):
        # Pause the session if still running
        self.session.pause()

        # Ask Paid / Unpaid status
        status, ok = QInputDialog.getItem(
            self, "Payment Status", "Select payment status:", ["Unpaid", "Paid"], 0, False
        )
        if not ok:
            return  # cancel saving if user closes dialog

        end_time_str = datetime.now().strftime("%H:%M:%S")
        
        # Ask who lost (Looser)
        players = [getattr(self.session, "player1", ""), getattr(self.session, "player2", "")]
        loser, ok_loser = QInputDialog.getItem(
            self, "Select Loser", "Who lost the game?", players, 0, False
        )
        if not ok_loser:
            return


        summary = {
            "table": self.session.table_id,
            "seconds": self.session.total_seconds(),
            "billing": self.session.billing_mode or "None",
            "amount": self.session.calculate_amount(),
            "timestamp": datetime.now().isoformat(timespec='seconds'),
            "player1": getattr(self.session, "player1", ""),
            "player2": getattr(self.session, "player2", ""),
            "paid": status,
            "start_time": getattr(self.session, "start_time_str", ""),
            "end_time": end_time_str,
            "loser": loser

        }


        # CSV file for today's date
        csv_filename = datetime.now().strftime("records_%Y-%m-%d.csv")


        # Determine if file exists
        try:
            with open(csv_filename, "r", encoding="utf-8") as f:
                file_exists = True
        except FileNotFoundError:
            file_exists = False

        # Append record or create new file
        with open(csv_filename, "a", newline='', encoding="utf-8") as csvfile:
            writer = csv.writer(csvfile)

            # Write header if file is new
            if not file_exists:
                writer.writerow([
    "Timestamp",
    "Table",
    "Game Type",
    "Duration",
    "Player 1",
    "Player 2",
    "Start Time",
    "End Time",
    "Loser",
    "Amount",
    "Paid/Unpaid"
])




            # Write the current session record
            writer.writerow([
    summary['timestamp'],
    summary['table'],
    summary['billing'],
    self._format_s(summary['seconds']),
    summary['player1'],
    summary['player2'],
    summary['start_time'],
    summary['end_time'],
    summary['loser'],
    f"{summary['amount']:.2f}",
    summary['paid']
])



        # Reset session state and UI
        self.session.cancel_and_reset()
        self.time_label.setText("00:00:00")
        self.amount_label.setText("")
        self.save_btn.hide()
        self.frame_btn.show()
        self.century_btn.show()
        
        if hasattr(self.parent(), "update_close_button"):
            self.parent().update_close_button()


# Settings Dialog
class SettingsDialog(QDialog):
    def __init__(self, base_rate: float, frame_price: float, multiplier: float, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Default Rates")
        self.setModal(True)
        self.base_rate = base_rate
        self.frame_price = frame_price
        self.multiplier = multiplier

        layout = QFormLayout()
        self.rate_edit = QLineEdit(str(self.base_rate))
        self.frame_edit = QLineEdit(str(self.frame_price))
        self.mult_edit = QLineEdit(str(self.multiplier))

        layout.addRow("Rate per minute:", self.rate_edit)
        layout.addRow("Frame price:", self.frame_edit)
        layout.addRow("Century multiplier:", self.mult_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        v = QVBoxLayout()
        v.addLayout(layout)
        v.addWidget(buttons)
        self.setLayout(v)

    def get_values(self):
        try:
            rate = float(self.rate_edit.text())
            frame = float(self.frame_edit.text())
            mult = float(self.mult_edit.text())
            return max(0.0, rate), max(0.0, frame), max(0.0, mult)
        except Exception:
            return self.base_rate, self.frame_price, self.multiplier


# Main Window
class MainWindow(QMainWindow):
    def __init__(self, table_count=4):
        super().__init__()
        icon_path = os.path.join(os.path.dirname(__file__), "SnookerLogo.ico")
        self.setWindowIcon(QIcon(icon_path))

        self.setWindowTitle("Snooker Club Manager")
        self.resize(1100, 700)

        # central widget
        central = QWidget()
        self.setCentralWidget(central)

        # grid for table cards (2x2)
        grid = QGridLayout()
        grid.setSpacing(18)
        central.setLayout(grid)

        # create sessions and cards
        self.cards = []
        for i in range(1, table_count + 1):
            sess = TableSession(i)
            # set defaults (can be changed via Settings)
            sess.rate_per_minute = 10.0
            sess.frame_price = 150.0
            sess.century_multiplier = 2.0

            card = TableCard(sess)
            self.cards.append(card)
            r = (i - 1) // 2
            c = (i - 1) % 2
            grid.addWidget(card, r, c)



        # add right-side toolbar mimic (vertical) — simple layout using dock-like frame
        right_frame = QFrame()
        right_frame.setFixedWidth(100)
        right_layout = QVBoxLayout()
        right_layout.setAlignment(Qt.AlignTop)
        right_frame.setLayout(right_layout)

        # add some large round icon-like buttons (food, history, export placeholders)
        for label in ["🍽", "⏱", "📁", "⬆️"]:
            b = QPushButton(label)
            b.setFixedSize(64, 64)
            b.setStyleSheet("font-size:20px; border-radius:12px; background:#ffffff22;")
            right_layout.addWidget(b)
            right_layout.addSpacing(8)


    def update_close_button(self):
        """Disable close button if any session is running, enable only if all paused."""
        any_running = any(card.session.running for card in self.cards)
        flags = self.windowFlags()

        if any_running:
            # Disable close button
            self.setWindowFlags(flags & ~Qt.WindowCloseButtonHint)
        else:
            # Enable close button when no tables are running
            self.setWindowFlags(flags | Qt.WindowCloseButtonHint)

        self.show()  # Refresh window to apply new flags


    def closeEvent(self, event):
        """Auto-save all running games on exit."""
        unsaved = []

        for card in self.cards:
            sess = card.session

            if sess.running:   # game is running
                sess.pause()

                summary = {
                    "timestamp": datetime.now().isoformat(timespec='seconds'),
                    "table": sess.table_id,
                    "billing": sess.billing_mode or "None",
                    "seconds": sess.total_seconds(),
                    "player1": getattr(sess, "player1", ""),
                    "player2": getattr(sess, "player2", ""),
                    "amount": sess.calculate_amount(),
                    "paid": "Unpaid",     # default since not saved manually
                    "start_time": getattr(sess, "start_time_str", ""),
                    "end_time": datetime.now().strftime("%H:%M:%S"),
                    "loser": ""           # unknown because no loser selected
                }

                unsaved.append(summary)

        # If no running games — exit normally
        if not unsaved:
            event.accept()
            return

        # Save all unsaved sessions to CSV
        csv_filename = datetime.now().strftime("records_%Y-%m-%d.csv")

        # Check if file exists
        try:
            with open(csv_filename, "r", encoding="utf-8") as f:
                file_exists = True
        except FileNotFoundError:
            file_exists = False

        # Append / create
        with open(csv_filename, "a", newline='', encoding="utf-8") as csvfile:
            writer = csv.writer(csvfile)

            if not file_exists:
                writer.writerow([
                    "Timestamp", "Table", "Game Type", "Duration",
                    "Player 1", "Player 2",
                    "Start Time", "End Time",
                    "Loser",
                    "Amount", "Paid/Unpaid"
                ])


            for s in unsaved:
                writer.writerow([
                    s["timestamp"],
                    s["table"],
                    s["billing"],
                    self.cards[0]._format_s(s["seconds"]),
                    s["player1"],
                    s["player2"],
                    s["start_time"],
                    s["end_time"],
                    s["loser"],
                    f"{s['amount']:.2f}",
                    s["paid"]
                ])


        event.accept()

    


    def open_settings(self):
        # get current defaults from the first card's session
        if not self.cards:
            return
        s = self.cards[0].session
        dlg = SettingsDialog(s.rate_per_minute, s.frame_price, s.century_multiplier, self)
        if dlg.exec_():
            rate, frame, mult = dlg.get_values()
            # apply to all sessions that are idle
            for card in self.cards:
                card.session.rate_per_minute = rate
                card.session.frame_price = frame
                card.session.century_multiplier = mult
                card.rate_edit.setText(str(rate))
                card.frame_edit.setText(str(frame))
                card.mult_edit.setText(str(mult))
                card.refresh_ui()


# Run application
def main():
    app = QApplication(sys.argv)
    w = MainWindow(table_count=4)
    w.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    app = QApplication(sys.argv)

    app.setWindowIcon(QIcon("SnookerLogo.ico"))  # <-- Important for outside icon

    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
    
