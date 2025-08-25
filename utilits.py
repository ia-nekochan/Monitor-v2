import os
import sys

from PySide6.QtCore import QSize, QPropertyAnimation, QTimer
from PySide6.QtGui import QIcon, QTextCharFormat, QFont, QTextBlockFormat, QTextDocument, QTextCursor, Qt, QImage, \
    QPixmap, QColor, QPainter
from PySide6.QtWidgets import QPushButton, QWidget, QVBoxLayout, QLineEdit, QListWidget, QDialog, QLabel, QFileDialog, \
    QTextEdit, QHBoxLayout

from config import Configurations


class B_Message(QDialog):
    def __init__(self, parent, type, message, title=None, timer=2000):
        super().__init__(parent)

        if type:
            self.color = QColor(124, 252, 0, 200)
            self.image = get_path('ok.png')
        else:
            self.color = QColor(255, 99, 71, 210)
            self.image = get_path('error.png')

        self.timer_duration = timer

        # Настройка окна без рамок и с прозрачным фоном
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)  # Устанавливаем прозрачный фон

        central_layout = QHBoxLayout()

        qimage = QImage(self.image).scaled(60, 60)
        pixmap = QPixmap(qimage)

        label_image = QLabel()
        label_image.setContentsMargins(0, 0, 0, 0)
        label_image.setPixmap(pixmap)

        central_layout.addWidget(label_image)

        labels_layout = QVBoxLayout()

        if title:
            label = QLabel(title)
            label.setFont((QFont("Arial", 18)))
            label.setContentsMargins(0, 0, 0, 0)

            labels_layout.addWidget(label)

        label1 = QLabel(message)
        label1.setFont((QFont("Arial", 12)))
        label1.setContentsMargins(0, 0, 0, 0)

        labels_layout.addWidget(label1)

        self.setLayout(central_layout)
        central_layout.addLayout(labels_layout)

        QTimer.singleShot(self.timer_duration, self.startCloseAnimation)

        self.animation = QPropertyAnimation(self, b"windowOpacity")
        self.animation.setDuration(100)  # Длительность анимации в миллисекундах
        self.animation.setStartValue(0)
        self.animation.setEndValue(1)
        self.animation.start()

    def startCloseAnimation(self):
        # Анимация исчезновения окна
        self.close_animation = QPropertyAnimation(self, b"windowOpacity")
        self.close_animation.setDuration(100)
        self.close_animation.setStartValue(1)  # Начальная непрозрачность
        self.close_animation.setEndValue(0)  # Конечная непрозрачность
        self.close_animation.finished.connect(self.accept)  # Закрыть окно после анимации
        self.close_animation.start()  # Запуск анимации

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)  # Включаем сглаживание

        # Устанавливаем цвет фона (салатовый цвет с полупрозрачностью)
        background_color = self.color
        painter.setBrush(background_color)

        # Убираем обводку
        painter.setPen(Qt.NoPen)  # Отключаем рисование контура

        radius = 20  # Радиус закругления
        painter.drawRoundedRect(self.rect(), radius, radius)

def get_path(name_file):
    dir_name = 'resurses'

    try:
        if hasattr(sys, '_MEIPASS'):
            dir_path = os.path.join(sys._MEIPASS, dir_name)
            path = os.path.join(dir_path, name_file)

        else:
            path = os.path.join(dir_name, name_file)

        return path

    except:
        return None


def create_button(layout, icon, func, tooltip):
    button = QPushButton()
    button.setIcon(QIcon(get_path(icon)))
    button.setIconSize(QSize(30, 30))
    button.setFixedSize(QSize(30, 30))
    button.setToolTip(tooltip)

    button.clicked.connect(func)

    layout.addWidget(button)

    return button


def add_info_tab(notebook, name_tab, func):
    info_tab = QWidget()
    layout = QVBoxLayout(info_tab)

    search_input = QLineEdit()
    search_input.setPlaceholderText("Пошук...")
    search_input.textChanged.connect(lambda: search_in_list(search_input, info_list))
    layout.addWidget(search_input)

    info_list = QListWidget()
    layout.addWidget(info_list)

    info_list.itemClicked.connect(func)

    notebook.addTab(info_tab, name_tab)

    return info_list, layout


def search_in_list(search_input, list_searched):
    search_text = search_input.text().lower()
    for index in range(list_searched.count()):
        item = list_searched.item(index)
        item.setHidden(search_text not in item.text().lower())


class DoubleInputDialog(QDialog):
    def __init__(self, title, label1, label2, input1="", input2=""):
        super().__init__()

        self.setWindowTitle(title)
        self.setWindowIcon(QIcon(get_path("gear.png")))

        self.layout = QVBoxLayout(self)

        self.label1 = QLabel(label1)
        self.input1 = QLineEdit(input1)
        self.label2 = QLabel(label2)
        self.input2 = QLineEdit(input2)

        self.ok_button = QPushButton("OK")
        self.cancel_button = QPushButton("Cancel")

        self.ok_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)

        self.layout.addWidget(self.label1)
        self.layout.addWidget(self.input1)
        self.layout.addWidget(self.label2)
        self.layout.addWidget(self.input2)
        self.layout.addWidget(self.ok_button)
        self.layout.addWidget(self.cancel_button)

    def get_inputs(self):
        return self.input1.text(), self.input2.text()


class EmptyPath(Exception):
    pass


class EmptyFile(Exception):
    pass


def ask_path():
    options = QFileDialog.Options()

    path, _ = QFileDialog.getOpenFileName(
        None,
        "Выберите файл",
        "",
        "FileDB (*fdb);;Все файлы (*)",
        options=options
    )

    if path:
        if os.path.exists(path):
            return path

        raise EmptyFile("Файла не існує.")

    raise EmptyPath("Шлях порожній.")


class PasswordEmpty(Exception):
    pass


def ask_password():
    dialog = PasswordDialog()
    if not dialog.exec() == QDialog.Accepted:
        raise

    password = dialog.get_password()
    if not password:
        raise PasswordEmpty('Поле паролю порожнє!')

    return password


class PasswordDialog(QDialog):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Введіть пароль")
        self.setWindowIcon(QIcon(get_path("gear.png")))

        layout = QVBoxLayout()

        self.label = QLabel("Пароль:")
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)

        self.ok_button = QPushButton("ОК")
        self.cancel_button = QPushButton("Відміна")

        self.ok_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)

        layout.addWidget(self.label)
        layout.addWidget(self.password_input)
        layout.addWidget(self.ok_button)
        layout.addWidget(self.cancel_button)

        self.setLayout(layout)

    def get_password(self):
        return self.password_input.text()


class FiltersDialog(QDialog):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Налаштування фільтрів")
        self.setWindowIcon(QIcon(get_path("filters.png")))

        self.layout = QVBoxLayout(self)
        self.text_edit = QTextEdit()

        self.text_format = QTextCharFormat()
        self.text_format.setFontPointSize(14)
        self.text_format.setFontWeight(QFont.Normal)

        self.block_format = QTextBlockFormat()
        self.block_format.setLineHeight(120.0, 1)

        document = QTextDocument()
        cursor = QTextCursor(document)

        filters = Configurations().get_filters()
        str_filters = "\n".join(filters)

        cursor.insertText(str_filters, self.text_format)
        cursor.select(QTextCursor.Document)
        cursor.mergeBlockFormat(self.block_format)
        cursor.clearSelection()

        self.text_edit.setDocument(document)

        self.ok_button = QPushButton("OK")
        self.cancel_button = QPushButton("Відміна")

        self.ok_button.clicked.connect(self.edit)
        self.cancel_button.clicked.connect(self.reject)

        self.layout.addWidget(self.text_edit)
        self.layout.addWidget(self.ok_button)
        self.layout.addWidget(self.cancel_button)

    def edit(self):
        filters = self.text_edit.toPlainText().split('\n')
        Configurations().edit_filters(filters)
        self.accept()


def trying_del(widget):
    try:
        widget.deleteLater()
    except:
        pass
