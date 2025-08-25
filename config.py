import configparser
import os


class Configurations:
    def __init__(self):
        self.config_file = "config.ini"
        self.config = configparser.ConfigParser()
        self.config.optionxform = str

        if not os.path.exists(self.config_file):
            self.create_default_config()

        self.read_config()

    def create_default_config(self):
        self.config['Каси'] = {
            'Каса1': '127.0.0.1',
        }

        self.config['Фільтри'] = {
            'Фільтр_1': 'FROM',
        }

        with open(self.config_file, 'w', encoding='utf-8') as configfile:
            self.config.write(configfile)

    def read_config(self):
        with open(self.config_file, 'r', encoding='utf-8') as configfile:
            self.config.read_file(configfile)

    def get_devices(self):
        names = []
        ips = []

        for key, value in self.config['Каси'].items():
            names.append(key)
            ips.append(value)

        return names, ips

    def add_device(self, new_device_name, new_device_ip):
        self.config['Каси'][new_device_name] = new_device_ip

        with open(self.config_file, 'w', encoding='utf-8') as configfile:
            self.config.write(configfile)

    def del_device(self, device_name, device_ip):
        for key, value in self.config['Каси'].items():
            if key == device_name or value == device_ip:
                del self.config['Каси'][key]
                break

        with open(self.config_file, 'w', encoding='utf-8') as configfile:
            self.config.write(configfile)

    def edit_devices(self, device_list):
        self.config['Каси'].clear()
        for device in device_list:
            self.config['Каси'][device.name] = device.ip

        with open(self.config_file, 'w', encoding='utf-8') as configfile:
            self.config.write(configfile)

    def edit_filters(self, new_filters):
        self.config['Фільтри'].clear()

        for value in new_filters:
            if value == "":
                continue
            self.config['Фільтри'][f"Фільтр_{len(self.config['Фільтри']) + 1}"] = value

        with open(self.config_file, 'w', encoding='utf-8') as configfile:
            self.config.write(configfile)

    def get_filters(self):
        filtrates = []
        for key, value in self.config['Фільтри'].items():
            filtrates.append(value)
        return filtrates
