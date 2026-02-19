"""Module for handling logging operations in the bidsinfoglobal system."""

from collections import deque
import threading
import time
import os
import colorama
from colorama import Fore, Back, Style

from bidsinfoglobal import config
from bidsinfoglobal import functions as fn


class Logging:

    """
    A class to handle logging operations.

    This class implements a thread-safe logging mechanism that writes logs to a file.

    Attributes:
        script_name (str): Name of the script using this logger.
        filename (str): Name of the log file.
        filepath (str): Full path to the log file.
        log_queue (deque): A thread-safe queue to store log messages.
        log_thread (Thread): A daemon thread that writes logs to the file.
    """
    def __init__(self, script_name, color_logs=True):
        self.script_name = script_name
        self.color_logs = color_logs
        self.filename = self.script_name + '_' + fn.get_dwt('%Y-%m-%d-%H-%M-%S') + '.log'
        # Create date-based folder structure like Script_runner.py
        self.filepath = config.LOG_PATH + '/' + self.filename
        self.log_queue = deque()

        if self.color_logs:
            self.LOG_COLORS = {
                "DEBUG": Fore.CYAN + Style.DIM,
                "INFO": Fore.WHITE + Style.BRIGHT,
                "WARNING": Fore.YELLOW + Style.BRIGHT,
                "ERROR": Fore.RED + Style.BRIGHT,
                "CRITICAL": Back.RED + Fore.WHITE + Style.BRIGHT
            }
            colorama.init()

        # Ensure directory exists, then ensure file exists
        os.makedirs(os.path.dirname(self.filepath), exist_ok=True)
        open(self.filepath, 'a').close()

        # Start a daemon thread to write logs to the file
        self.log_thread = threading.Thread(target=self.write_logs_to_file, daemon=True)
        self.log_thread.start()

    def log(self, message: str, category: str = 'INFO', exception=None):
        """
        Add a log message to the queue.

        Args:
            message (str): The log message.
            category (str, optional): The log category. Defaults to 'INFO'.
            exception (Exception, optional): An exception object for error logs. Defaults to None.
            color_logs (bool, optional): Enables colored log output (True for colored, False for plain).
        """
        category = category.upper()
        if category not in ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']:
            raise ValueError(f"{category} category not supported. Possible Categories: ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']")

        if exception:
            log_text = f'{fn.get_dwt()} - {self.script_name} - {category}[{type(exception).__name__}] - {message} ===> {exception}'
        else:
            log_text = f'{fn.get_dwt()} - {self.script_name} - {category} - {message}'

        self.log_queue.append(log_text)

        if self.color_logs:
            print(self.LOG_COLORS[category] + log_text + Style.RESET_ALL)
        else:
            print(log_text)

    def write_logs_to_file(self):
        """
        Write logs from the queue to the file.

        This method runs in a separate thread and continuously checks for new log messages in the queue.
        """
        while True:
            if self.log_queue:
                with open(self.filepath, 'a') as f:
                    while self.log_queue:
                        log_entry = self.log_queue.popleft()
                        f.write(log_entry + '\n')
            time.sleep(1)  # Sleep to avoid high CPU usage

