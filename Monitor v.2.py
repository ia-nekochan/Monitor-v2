import json
import os
import subprocess
import sys
import tempfile
import weakref
from datetime import datetime

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QPalette, QColor, QFont, QTextDocument, QTextCursor, \
    QTextCharFormat, QTextBlockFormat, QIcon, QAction, QPixmap, QImage
from PySide6.QtWidgets import (QMainWindow, QWidget, QHBoxLayout,
                               QVBoxLayout, QGroupBox, QListWidget,
                               QListWidgetItem, QTabWidget, QTextEdit,
                               QApplication, QLabel, QPushButton, QMessageBox, QDialog, QMenu, QSystemTrayIcon,
                               QSizePolicy, QLineEdit, QProgressBar)

import IO
import utilits
from config import Configurations

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        # Создаем трей
        self.tray_icon = Tray(self)

        # Установка иконки
        self.setWindowTitle("Монітор")
        self.setWindowIcon(QIcon(utilits.get_path("logo.png")))

        # Создание контейнера
        central_widget = QWidget(self)
        self.setCentralWidget(central_widget)

        layout = QHBoxLayout(central_widget)

        # Размечаем и создаем зону списка устройств
        device_list_box = QGroupBox('Каси')

        device_list_box.setMinimumSize(300, 200)
        device_list_box.setMaximumSize(300, 2000)

        layout.addWidget(device_list_box)

        device_list_box_layout = QVBoxLayout(device_list_box)

        self.list_devices = ListDevices(self.add_tab, self.close_tab, self.tray_icon.show_notification)
        device_list_box_layout.addWidget(self.list_devices)

        # Cоздаем и подключаем рабочую зону с устройством
        self.work_device_space = QTabWidget()
        layout.addWidget(self.work_device_space)

        self.work_device_space.setTabsClosable(True)
        self.work_device_space.tabCloseRequested.connect(self.close_tab)

        self.resize(1300, 700)

    # -----------------------------------------------
    # Управление вкладками
    def close_tab(self, index=None, target_tab_name=None):
        if index is not None and index >= 0:
            tab = self.work_device_space.widget(index)

            tab.deleteLater()

            self.work_device_space.removeTab(index)

        elif target_tab_name is not None:
            for index in range(self.work_device_space.count()):
                tab_name = self.work_device_space.tabText(index)

                if tab_name == target_tab_name:
                    tab = self.work_device_space.widget(index)

                    tab.deleteLater()

                    self.work_device_space.removeTab(index)
                    break

    def add_tab(self, device):
        if device.status == "offline":
            QMessageBox.critical(self, "Помилка", "Пристрій не в мережі", QMessageBox.Ok)
            return
        elif device.status == "waiting":
             QMessageBox.critical(self, "Помилка", "Йде ініціалізація пристрою", QMessageBox.Ok)
             return

        for index in range(self.work_device_space.count()):
            if device.ip == self.work_device_space.tabText(index):
                self.work_device_space.setCurrentIndex(index)
                return

        tab = DeviceTab(device)
        tab_index = self.work_device_space.addTab(tab, device.ip)

        self.work_device_space.setCurrentIndex(tab_index)

    def show_errors(self, error):
        utilits.B_Message(self, False, error, title="Помилка!").exec()

    # -----------------------------------------------
    # Кастомные события
    def closeEvent(self, event):
        event.ignore()
        self.hide()

        self.tray_icon.showMessage(
            "Робота у фоні...",
            "Спостереження продовжується",
            QSystemTrayIcon.Information,
            5000
        )

    @staticmethod
    def exit_program():
        os._exit(0)


class Tray(QSystemTrayIcon):
    def __init__(self, parent):
        super().__init__(parent)

        self.setIcon(QIcon(utilits.get_path("gear.png")))

        log_action = QAction("Відкрити лог", self)
        log_action.triggered.connect(self.open_log_program)

        quit_action = QAction("Вийти", self)
        quit_action.triggered.connect(self.parent().exit_program)

        tray_menu = QMenu()
        tray_menu.addAction(log_action)
        tray_menu.addAction(quit_action)

        self.setContextMenu(tray_menu)
        self.show()

        self.activated.connect(self.show_main_windows)
        self.messageClicked.connect(self.show_main_windows)

        self.setToolTip("Спостерігаємо...")

    def show_notification(self, device):
        if datetime.now().hour > 20:
            return

        self.showMessage(
            "Втрата зв'язку!",
            f"Пристрій {device.name} - {device.ip} перестав відповідати...",
            QSystemTrayIcon.Critical,
            5000
        )

    @staticmethod
    def open_log_program():
        now = datetime.now()

        dir = r"Logs\\"
        folder = now.strftime('%Y-%m')
        file = now.strftime('%d.%m.%Y') + '.log'

        os.startfile(os.path.join(dir + folder, file))

    def show_main_windows(self):
        self.parent().show()


class ListDevices(QListWidget):
    def __init__(self, add_tab_func, close_tab_func, show_lost_func):
        super().__init__()

        self.close_tab_func = close_tab_func

        # Устанавливаем перетаскивание
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDragDropMode(QListWidget.InternalMove)

        # Подключаем события
        self.itemClicked.connect(add_tab_func)
        self.model().rowsMoved.connect(self.on_drop)

        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.show_context_menu)

        # Загружаем список устройст из конфига
        names, addresses = Configurations().get_devices()
        for name, ip in zip(names, addresses):
            device = Device(name, ip)

            self.addItem(device)

        # Включаем просмотр за устройствами
        self.monitor = IO.DeviceMonitor(self)

        self.monitor.device_lost.connect(show_lost_func)
        self.monitor.device_update_status.connect(self.update_device_status)

        self.monitor.start()
    
    # -----------------------------------------------
    # Обновление статуса устройства из монитора
    def update_device_status(self, device):      
        device.set_status(device.status)

    # -----------------------------------------------
    # Манипуляции со списком
    def on_drop(self):
        device_list = []
        for index in range(self.count()):
            device = self.item(index)
            device_list.append(device)

        Configurations().edit_devices(device_list)

    # -----------------------------------------------
    # Контекстное меню
    def show_context_menu(self, position):
        item = self.itemAt(position)

        context_menu = QMenu()

        if item:
            delete_action = QAction("Видалити", self)
            delete_action.triggered.connect(lambda: self.del_device_context_menu(item))
            context_menu.addAction(delete_action)

            edit_action = QAction("Редагувати", self)
            edit_action.triggered.connect(lambda: self.edit_device_context_menu(item))
            context_menu.addAction(edit_action)

        add_action = QAction("Додати", self)
        add_action.triggered.connect(lambda: self.add_device_context_menu())
        context_menu.addAction(add_action)

        context_menu.exec(self.viewport().mapToGlobal(position))

    def add_device_context_menu(self):
        dialog = utilits.DoubleInputDialog("Новий пристрій", "Ім'я:", "IP:")
        if dialog.exec() == QDialog.Accepted:
            name, ip = dialog.get_inputs()

            Configurations().add_device(name, ip)
            device = Device(name, ip)

            self.addItem(device)

            device.set_status("waiting")

    def del_device_context_menu(self, item):
        Configurations().del_device(item.name, item.ip)
        self.close_tab_func(target_tab_name=item.ip)

        item.watching = False

        index = self.row(item)
        self.takeItem(index)

    def edit_device_context_menu(self, item):
        dialog = utilits.DoubleInputDialog("Редагування пристрою", "Ім'я:", "IP:", item.name, item.ip)
        if dialog.exec() == QDialog.Accepted:
            name, ip = dialog.get_inputs()

            Configurations().del_device(item.name, item.ip)
            self.close_tab_func(target_tab_name=item.ip)

            item.watching = False

            index = self.row(item)
            self.takeItem(index)

            device = Device(name, ip)
            self.insertItem(index, device)

            self.on_drop()

            device.set_status("waiting")


class DeviceTab(QWidget):
    def __init__(self, device):
        super().__init__()

        self.device = device
        self.device.tab = weakref.ref(self)

        # Создаем вертикальный контейнер
        layout = QVBoxLayout(self)

        # Создаем контейнер управления, настраиваем в нем пространство
        controled_panel = QHBoxLayout()
        layout.addLayout(controled_panel)

        controled_panel.setContentsMargins(0, 0, 0, 0)
        controled_panel.setSpacing(0)

        # Создаем контейнер для кнопок, настраиваем пространство в нем
        buttons_panel = QHBoxLayout()
        controled_panel.addLayout(buttons_panel)

        controled_panel.setAlignment(buttons_panel, Qt.AlignLeft)  # Прижимаем его к левой части контейнер управления

        buttons_panel.setSpacing(20)
        buttons_panel.setContentsMargins(0, 0, 0, 0)

        # Заполняем контейнер кнопками
        buttons_settings = [
            ("frash.png", self.load_preview_info, "Повернутися/Оновити сьогодняшній лог"),
            ("reboot.png", lambda: self.device.start_io_thread('reboot', self.show_info_window, password=True),
             "Перезавантажити пристрій"
             ),
            ("log.png", lambda: os.startfile(os.path.join(tempfile.gettempdir(), self.select_file)),
             "Відкрити лог у текстовому редакторі"
             ),
            ("block.png", lambda: self.device.start_io_thread(
                'blocking', self.show_info_window, password=True),
            "Заблокувати касу/Розблокувати касу"),
            ("ssh.png", lambda: subprocess.Popen(['cmd', '/k', f'ssh root@{self.device.ip}']), "Відкрити консоль SSH"),
            ("filters.png", lambda: utilits.FiltersDialog().exec(), "Змінити фільтрацію лога"),
            ("update.png", lambda: self.device.start_io_thread(
                'update_serv', self.show_info_window, password=True, path=True),
            "Оновити серверну частину пристроя"
             )
        ]

        for button_setting in buttons_settings:
            utilits.create_button(buttons_panel, *button_setting)

        # Создаем контейнер для надписей, настраиваем в нем пространство
        labels_panel = QHBoxLayout()
        controled_panel.addLayout(labels_panel)

        labels_panel.setSpacing(2)
        labels_panel.setContentsMargins(0, 0, 0, 0)

        controled_panel.setAlignment(labels_panel, Qt.AlignLeft)  # Прижимаем его к правой части контейнер управления

        # Наполняем контейнер надписями
        label_device_name = QLabel(self.device.name)  # Название устройства

        label_device_name.setFont((QFont("Arial", 14)))
        label_device_name.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

        labels_panel.addWidget(label_device_name)

        self.label_device_reboot = self.LabelReboots(self.move_text_position, self)  # Количество перезагрузок

        labels_panel.addWidget(self.label_device_reboot)
        labels_panel.addWidget(self.label_device_reboot.label_color_quantity)

        # Создаем горизонтальний контейнер для рабочей области
        work_space = QHBoxLayout()

        layout.addLayout(work_space)

        # Создаем область с текстом
        self.text_space_edit = QTextEdit()

        self.text_format = QTextCharFormat()
        self.text_format.setFontPointSize(14)
        self.text_format.setFontWeight(QFont.Normal)

        self.block_format = QTextBlockFormat()
        self.block_format.setLineHeight(120.0, 1)

        work_space.addWidget(self.text_space_edit)

        # Размечаем область для панели с информацией
        info_box = QGroupBox('Інформація о касі')

        info_box.setMinimumSize(253, 200)
        info_box.setMaximumSize(253, 2000)

        work_space.addWidget(info_box)

        info_box_layout = QVBoxLayout(info_box)

        # Создаем виджет с вкладками и добавляе его в область с информацией
        self.info_notebook = QTabWidget()
        info_box_layout.addWidget(self.info_notebook)

        # Создаем главную вкладку, наполняем ее
        def add_main_tab_info():
            self.main_tab_log_list, self.main_tab_info_layout = utilits.add_info_tab(
                self.info_notebook, 'Main', self.load_log
            )

            # Создаем поле со скриншотом
            self.device_screenshot = self.ScreenshotLabel(self)

            self.device_screenshot.setAlignment(Qt.AlignmentFlag.AlignCenter)

            update_screenshot_button = QPushButton()
            update_screenshot_button.setText("Оновити")
            func = lambda: self.device.start_io_thread('download_screenshot',
                                                       self.device_screenshot.update_image)
            update_screenshot_button.clicked.connect(func)

            # Создаем поле с базой данных
            self.device_db_size = QLabel(f"Розмір бази даних: {self.device.size_db}mb")

            self.device_db_size.setWordWrap(True)
            self.device_db_size.setAlignment(Qt.AlignCenter)
            self.device_db_size.setContentsMargins(0, 20, 0, 0)

            repair_db_button = QPushButton()
            repair_db_button.setText("Підміна файлу бази")
            repair_db_button.clicked.connect(
                lambda: self.device.start_io_thread(
                    'repair_device_db', self.show_info_window, password=True, path=True))

            # Вертикальный контейнер для надписей в нижних краях
            dev_info_layout = QHBoxLayout()

            self.device_exellio_serial = self.PeripheryLabel(self)
            self.device_exellio_serial.setText(self.device.exellio)

            self.device_serv_ver_label = QLabel()
            self.device_serv_ver_label.setFont(QFont("Arial", 8))
            self.device_serv_ver_label.setContentsMargins(0, 25, 0, 0)
            self.device_serv_ver_label.setToolTip('Версія серверної частини на пристрої')

            # Добавляем все во вкладку
            self.main_tab_info_layout.addWidget(self.device_screenshot)
            self.main_tab_info_layout.addWidget(update_screenshot_button)
            self.main_tab_info_layout.addWidget(self.device_db_size)
            self.main_tab_info_layout.addWidget(repair_db_button)

            self.main_tab_info_layout.addLayout(dev_info_layout)
            dev_info_layout.addWidget(self.device_exellio_serial, alignment=Qt.AlignLeft)
            dev_info_layout.addWidget(self.device_serv_ver_label, alignment=Qt.AlignRight)

        add_main_tab_info()

        # Создаем вкладку с архивными логами
        def add_tab_arhive():
            self.tab_arhive_list, self.tab_arhive_layout = utilits.add_info_tab(
                self.info_notebook, 'Log_Zips', self.load_log
            )

        add_tab_arhive()

        # Создаем вкладку с чеками
        def add_tab_checks():
            self.tab_checks_list, self.tab_checks_layout = utilits.add_info_tab(
                self.info_notebook, 'Чеки', lambda item: self.move_text_position(item.data(3))
            )

        add_tab_checks()

        # Создаем вкладку с настройками
        def add_tab_profex_info():
            self.tab_profex_info, self.tab_profex_info_layout = utilits.add_info_tab(
                self.info_notebook, 'Profex', self.load_text_file
            )

            # Файлы настроек
            settings_files = ["log_replicator.txt",
                              "config_replicator.xml", "arm_error.log",
                              "BPOS.log", "config.xml",
                              "equipment.xml", "scripts.log"]

            # Добавляем файлы в лист
            for setting in settings_files:
                self.tab_profex_info.addItem(setting)

            # Лист ошибок
            monos_label = QLabel("MonoCrashes")
            monos_label.setAlignment(Qt.AlignCenter)
            self.tab_profex_info_layout.addWidget(monos_label)

            self.monos_list = QListWidget()
            self.tab_profex_info_layout.addWidget(self.monos_list)

            self.profex_ver_label = QLabel(f'Версія касового ПО: {self.device.profex_ver}')
            self.profex_ver_label.setFont(QFont("Arial", 8))
            self.profex_ver_label.setContentsMargins(0, 25, 0, 0)
            
            self.tab_profex_info_layout.addWidget(self.profex_ver_label, alignment=Qt.AlignLeft)

        add_tab_profex_info()

        # Добавляем статус бар
        self.progress_bar = QProgressBar(self)
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setAlignment(Qt.AlignCenter)

        layout.addWidget(self.progress_bar)

        self.load_preview_info()

    def change_tab_color(self, index, condition):
        if not condition:
            self.info_notebook.tabBar().setTabTextColor(index, "red")
        else:
            self.info_notebook.tabBar().setTabTextColor(index, "black")

    # -----------------------------------------------
    # Манипуляции с текстом
    def move_text_position(self, position):
        cursor = self.text_space_edit.textCursor()
        cursor.movePosition(QTextCursor.Start)

        for _ in range(position):
            cursor.movePosition(QTextCursor.NextBlock)

        self.text_space_edit.setTextCursor(cursor)
        self.text_space_edit.setFocus()
        self.text_space_edit.ensureCursorVisible()

    def insert_text(self, t_container=None, text=None, end=None):
        if t_container:
            try:
                text = t_container.text
                end = t_container.end

                self.progress_bar.hide()
            except:
                return

        self.text_space_edit.document().deleteLater()

        document = QTextDocument()

        cursor = QTextCursor(document)
        cursor.insertText(text, self.text_format)
        cursor.select(QTextCursor.Document)

        cursor.mergeBlockFormat(self.block_format)
        cursor.clearSelection()

        self.text_space_edit.setDocument(document)

        if end is True:
            self.text_space_edit.setTextCursor(cursor)

    # -----------------------------------------------
    # Выгрузка IOThread
    def upload_info(self, t_container):
        info = json.loads(t_container.raw_data)

        self.device.size_db = info.get("size_db", "?")
        self.device_db_size.setText(f"Розмір бази даних: {self.device.size_db}mb")

        self.main_tab_log_list.clear()
        for log_in_dir in info.get('logs_in_log_dir'):
            self.main_tab_log_list.addItem(log_in_dir)

        self.tab_arhive_list.clear()
        for log_in_arhiv_dir in info.get('logs_in_arhiv_dir'):
            self.tab_arhive_list.addItem(log_in_arhiv_dir)

        self.monos_list.clear()

        monos_list = info.get('monos')
        if len(monos_list) > 0:
            self.change_tab_color(3, False)
        else:
            self.change_tab_color(3, True)

        for mono in monos_list:
            self.monos_list.addItem(mono)

        exellio_serial = info.get('exellio_serial')
        if exellio_serial:
            self.device.exellio = exellio_serial
            self.device_exellio_serial.setText(self.device.exellio)

        self.device_serv_ver_label.setText(f"v.{info.get('self_version')}")
        
        profex_ver = info.get('profex_ver')
        if profex_ver:
            self.device.profex_ver = profex_ver
            self.profex_ver_label.setText(f'Версія касового ПО: {self.device.profex_ver}')
            
    def upload_text_file(self, t_container):
        self.label_device_reboot.update_labels(t_container)

        self.insert_text(t_container)

        self.upload_checks(t_container)

    def upload_checks(self, t_container):
        self.tab_checks_list.clear()

        try:
            list_checks = t_container.list_checks
        except:
            return

        for check in list_checks:
            index_line, check_number, total_sum = check

            item = QListWidgetItem()
            item.setText(f"№ {check_number.lstrip()} - {total_sum}")
            item.setData(3, index_line)

            self.tab_checks_list.addItem(item)

    def show_info_window(self, t_container):
        utilits.B_Message(self, True, t_container.message, title='Успіх').exec()

    # -----------------------------------------------
    # Постановка заданий IOThread
    def load_preview_info(self):
        self.device.start_io_thread('download_info', self.upload_info)

        self.load_log()

        self.device.start_io_thread('download_screenshot', self.device_screenshot.update_image)

    def load_log(self, item=None):
        self.progress_bar.show()

        if item:
            self.select_file = item.text() + ".log"
        else:
            self.select_file = f"ARMCore_{datetime.now().strftime('%d.%m.%Y')}.log"

        self.insert_text(text=f'Завантаження...\n {self.select_file}', end=True)

        self.device.start_io_thread('download_log', self.upload_text_file, log_file=self.select_file)

    def load_text_file(self, item):
        self.progress_bar.show()

        self.select_file = item.text()

        self.insert_text(text=f'Завантаження...\n {self.select_file}', end=True)
        self.device.start_io_thread('download_text_file', self.upload_text_file, text_file=self.select_file)

    # -----------------------------------------------
    # Надпись количества перезагрузок
    class LabelReboots(QLabel):
        def __init__(self, move_text_func, parent):
            super().__init__()

            self.setParent(parent)

            self.setText(" | Кількість перезавантажень:")
            self.setFont((QFont("Arial", 14)))
            self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

            self.move_text_func = move_text_func

            self.positions_list = []
            self.position_index = -1

            # Создаем и настраиваем индикатор количества перезагрузок
            self.label_color_quantity = QLabel()

            self.label_color_quantity.setFont((QFont("Arial", 14)))
            self.label_color_quantity.setFixedSize(30, 30)

            # Создаем цвета для текста
            self.green_palette = QPalette()
            self.green_palette.setColor(QPalette.WindowText, QColor("green"))

            self.red_palette = QPalette()
            self.red_palette.setColor(QPalette.WindowText, QColor("red"))

        def mousePressEvent(self, event):
            if event.button() == Qt.LeftButton:
                if not self.positions_list:
                    return

            if self.position_index > len(self.positions_list) - 2 and not len(self.positions_list) == 1:
                self.position_index = 0
            elif len(self.positions_list) == 1:
                self.position_index = 0
            else:
                self.position_index += 1

            self.move_text_func(self.positions_list[self.position_index])

        def update_labels(self, t_container):
            # Если контейнере функции отсутвует перезагрузки, убираем надписи
            try:
                str_reboots = t_container.str_device_rebooted
                position_in_log = t_container.rebooted_positions_in_log
            except:
                self.hide()
                self.label_color_quantity.hide()

                return

            # Выбор цвета надписи
            if int(str_reboots) > 0:
                self.label_color_quantity.setPalette(self.red_palette)
            else:
                self.label_color_quantity.setPalette(self.green_palette)

            # Устанавливаем текст и показываем
            self.label_color_quantity.setText(str_reboots)

            self.label_color_quantity.show()
            self.show()

            # Назначаем позиции в логе
            self.position_index = -1
            self.positions_list = position_in_log

    # -----------------------------------------------
    # Поле скриншота устройства
    class ScreenshotLabel(QLabel):
        def __init__(self, parent):
            super().__init__()

            self.setParent(parent)

            self.screenshot = None
            self.screenshot_path = os.path.join(tempfile.gettempdir(), 'screenshot.png')

            self.setToolTip('Розгорнути на весь екран')

        def update_image(self, t_container):
            try:
                width = t_container.width
                height = t_container.height
                rgb = t_container.rgb
            except:
                return

            # Собираем изображение и преобразуем
            self.screenshot = Image.frombytes('RGB', (width, height), rgb)

            self.screenshot = self.screenshot.convert("RGBA")

            # Преобразуем в объект QImage
            data_image = self.screenshot.tobytes()

            qimage = QImage(data_image, width, height, QImage.Format_RGBA8888)

            # Уменьшаем размер
            screenshot_from_tab = qimage.scaled(int(width * 0.2), int(height * 0.2),
                                                aspectMode=Qt.KeepAspectRatio,
                                                mode=Qt.SmoothTransformation)

            # Вставляем
            pixmap = QPixmap(screenshot_from_tab)
            self.setPixmap(pixmap)

        def mousePressEvent(self, event):
            if event.button() == Qt.MouseButton.LeftButton:
                if self.screenshot:
                    self.screenshot.save(self.screenshot_path)

                    os.startfile(self.screenshot_path)

    # -----------------------------------------------
    # Кликабельная надпись с информацией об переферии
    class PeripheryLabel(QLabel):
        def __init__(self, parent):
            super().__init__()

            self.setParent(parent)
            self.parent = weakref.ref(parent)

            self.setFont(QFont("Arial", 8))
            self.setContentsMargins(0, 25, 0, 0)
            self.setToolTip('Інформація о переферії пристроя')

        def mousePressEvent(self, event):
            if not event.button() == Qt.LeftButton:
                return

            self.open_info_window()

        def open_info_window(self):
            dialog = self.PeripheryWindow(self.parent().device, self.parent().show_info_window)
            dialog.exec()

        class PeripheryWindow(QDialog):
            def __init__(self, device, info_message):
                super().__init__()

                self.device = device
                self.info_message = info_message

                self.device.start_io_thread(
                    'get_periphery', self.input_info)

                self.setWindowTitle("Інформація о переферії пристроя")
                self.setWindowIcon(QIcon(utilits.get_path("filters.png")))

                layout = QVBoxLayout()

                # Инициализация полей ввода
                self.exellio_serial = QLineEdit(self.device.exellio)
                self.exellio_serial.setReadOnly(True)

                self.exellio_ip = QLineEdit()
                self.terminal_serial = QLineEdit()
                self.terminal_ip = QLineEdit()
                self.offtop = QLineEdit()

                label = QLabel("Exellio Serial:")
                layout.addWidget(label)
                layout.addWidget(self.exellio_serial)

                label2 = QLabel("Exellio IP:")
                layout.addWidget(label2)
                layout.addWidget(self.exellio_ip)

                label3 = QLabel("Terminal Serial:")
                layout.addWidget(label3)
                layout.addWidget(self.terminal_serial)

                label4 = QLabel("Terminal Connection:")
                layout.addWidget(label4)
                layout.addWidget(self.terminal_ip)

                label4 = QLabel("Примітки:")
                layout.addWidget(label4)
                layout.addWidget(self.offtop)

                # Список полей ввода
                self.input_lines = [self.exellio_ip, self.terminal_serial, self.offtop]

                # Установка полей ввода как только для чтения
                self.set_input_read_only(True)

                layout_buttons = QHBoxLayout()

                self.ok_button = QPushButton("OK")
                self.ok_button.clicked.connect(self.reject)

                self.edit_button = QPushButton("Редагувати")
                self.edit_button.clicked.connect(self.editing)

                layout_buttons.addWidget(self.ok_button)
                layout_buttons.addWidget(self.edit_button)

                layout.addLayout(layout_buttons)
                self.setLayout(layout)

                self.progress_bar = QProgressBar(self)
                self.progress_bar.setRange(0, 0)
                self.progress_bar.setAlignment(Qt.AlignCenter)

                layout.addWidget(self.progress_bar)

            def input_info(self, container):
                self.progress_bar.hide()

                try:
                    data_list = container.data_info.split('---')

                    if data_list[-1] == data_list[0]:
                        raise

                    for index, input_line in enumerate(self.input_lines):
                        input_line.setText(data_list[index])

                except:
                    pass

                self.terminal_ip.setText(data_list[-1])

            def set_input_read_only(self, read_only):
                """Устанавливает состояние полей ввода (только чтение или редактирование)."""
                for input_line in self.input_lines:
                    input_line.setReadOnly(read_only)

                    if not read_only:
                        input_line.last_text = input_line.text()

            def editing(self):
                # Разблокировка полей ввода
                self.set_input_read_only(False)

                self.ok_button.setText('Відміна')
                self.ok_button.clicked.disconnect()
                self.ok_button.clicked.connect(self.cancel_editing)

                self.edit_button.setText('Змінити')
                self.edit_button.clicked.disconnect()
                self.edit_button.clicked.connect(self.done_editing)

            def cancel_editing(self):
                # Блокировка полей ввода
                self.set_input_read_only(True)
                for input_line in self.input_lines:
                    input_line.setText(input_line.last_text)

                self.ok_button.setText('OK')
                self.ok_button.clicked.disconnect()
                self.ok_button.clicked.connect(self.reject)

                self.edit_button.setText('Редагувати')
                self.edit_button.clicked.disconnect()
                self.edit_button.clicked.connect(self.editing)

            def done_editing(self):
                data_info = b''
                for input_line in self.input_lines:
                    data_info += input_line.text().encode() + b'---'

                self.device.start_io_thread(
                    'edit_periphery', self.info_message, password=True, data_info=data_info)

                self.ok_button.setText('OK')
                self.ok_button.clicked.disconnect()
                self.ok_button.clicked.connect(self.reject)

                self.edit_button.setText('Редагувати')
                self.edit_button.clicked.disconnect()
                self.edit_button.clicked.connect(self.editing)

                self.accept()


class Device(QListWidgetItem):
    def __init__(self, name, ip):
        super().__init__()

        self.name = name
        self.ip = ip

        self.threads = {}

        self.watching = None
        self.set_status('offline')

        self.size_db = '?'
        self.exellio = '?'
        self.profex_ver = '?'
        self.tab = None

        self.setText(name)
        self.setFont(QFont("Arial", 12, QFont.Bold))

    def set_status(self, status):
        if status == "online":
            color = 'lightgreen'
            ico = 'connect.png'

        elif status == 'waiting':
            color = 'lightyellow'
            ico = 'waiting.png'

        else:
            color = 'lightcoral'
            ico = 'disconnect.png'

        self.setBackground(QBrush(QColor(color)))
        self.status = status
        self.setToolTip(status)

        self.setIcon(QIcon(utilits.get_path(ico)))

    def set_ico(self, str_os):
        if str_os == "Windows":
            ico = "windows.png"
        elif str_os == "Linux":
            ico = "linux.png"
        else:
            ico = "unknow.png"

        self.setIcon(QIcon(utilits.get_path(ico)))

    def start_io_thread(self, str_task, func_out, password=None, path=None, **kwargs):
        global window

        if password:
            try:
                password = utilits.ask_password()
                kwargs["password"] = password
            except utilits.PasswordEmpty as e:
                window.show_errors(str(e))
                return
            except Exception:
                return

        if path:
            try:
                path = utilits.ask_path()
                kwargs["path"] = path
            except Exception as e:
                window.show_errors(str(e))
                return

        _thread = IO.IOThread(self.ip, str_task, **kwargs)

        self.threads[_thread] = _thread

        _thread.signals.done.connect(func_out)
        _thread.signals.clear.connect(self.clear_io_thread)

        _thread.signals.error.connect(window.show_errors)

        _thread.start()

    def clear_io_thread(self, thread):
        try:
            thread.signals.done.disconnect()
        except:
            pass

        try:
            thread.signals.clear.disconnect()
        except:
            pass

        try:
            thread.signals.error.disconnect()
        except:
            pass

        thread.deleteLater()
        del self.threads[thread]


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
