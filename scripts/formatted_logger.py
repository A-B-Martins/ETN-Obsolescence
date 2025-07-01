
import logging, os, sys
from enum import IntEnum

class LoggingLevel(IntEnum):
	NOTSET		= logging.NOTSET	#0
	DEBUG		= logging.DEBUG		#10
	INFO		= logging.INFO		#20
	WARNING		= logging.WARNING	#30
	ERROR		= logging.ERROR		#40
	CRITICAL	= logging.CRITICAL	#50

class Formatter(logging.Formatter):
	def __init__(self):
		if os.name == 'nt':	# Check if the OS is Windows
			os.system('')	# Enables virtual terminal processing on Windows

	_colors = {
		"RESET": "\x1b[40m\x1b[0m",
		"DEBUG": "\x1b[38;5;51m",
		"INFO": "",
		"WARNING": "\x1b[38;5;228m",
		"ERROR": "\x1b[38;5;203m",
		"CRITICAL": "\x1b[48;5;226m\x1b[38;5;196m"
	}

	def format(self, record):
		log_message = f"{Formatter._colors[record.levelname]}{record.msg}{Formatter._colors["RESET"]}"
		return log_message

def get_logger(logging_mode, _id:str='py.logger', file=None):
	logger = logging.getLogger(_id)
	logger.setLevel(logging_mode)

	console_handler = logging.StreamHandler()
	console_handler.setFormatter(Formatter())
	#console_handler.terminator = ""
	logger.addHandler(console_handler)

	#if file: logger.addHandler(logging.FileHandler(file))

	return logger
