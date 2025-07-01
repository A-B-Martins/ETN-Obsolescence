
import requests, json, os, shutil

from os.path import realpath
from pathlib import Path

from .formatted_logger import LoggingLevel, get_logger

logger = get_logger(LoggingLevel.INFO, "py.maximo_querier")
parent_path = Path(__file__).resolve().parent.parent

class MaximoQuerier:
	_address			= "mxanywhere.eletronuclear.gov.br"
	_auth_endpoint		= "/maximo/oslc/login"
	_logout_endpoint	= "/maximo/oslc/logout"
	_query_endpoint		= "/maximo/oslc/os/mxwo"
	_siteid				= "ANGRA2"
	_key                = "wonum"
	
	def __init__(self, query_from_history:bool=False, endpoint=0):
		dump_file_stem = "maximo_query_history"
		self.dump_directory = Path(f'{parent_path}/data_dump')
		self.dump_file = Path(f"{self.dump_directory}/{dump_file_stem}.json")
		self.dump_backup = Path(f"{self.dump_directory}/{dump_file_stem}.backup.json")
		self.query_from_history = query_from_history

		query_endpoint = [
			("/maximo/oslc/os/mxwo", "wonum"),
			("/maximo/oslc/os/mxoperloc", "location"),
		]

		self._query_endpoint, self._key = query_endpoint[endpoint]

		if query_from_history:
			self.load()
		else:
			self.auth_url	= f"https://{self._address}{self._auth_endpoint}"
			self.logout_url	= f"https://{self._address}{self._logout_endpoint}"
			self.query_url	= f"https://{self._address}{self._query_endpoint}"
			
			self.query_history = {}

			self.session = requests.Session() # Persistent session
			self.login_payload = {
				'lean': 1,
				'_lid': os.getenv('MAXIMO_LID'),
				'_lpwd': os.getenv('MAXIMO_LPWD')
			}
			self.login()

	# Login into Maximo and obtain a session cookie
	def login(self):
		try:
			response = self.session.post(self.auth_url, data=self.login_payload) # Authenticate
			#self.cookie = response.headers.get('Set-Cookie')
			#logger.debug(f'{self.cookie}\n')
			logger.debug(f'{response.text}\n')
			logger.debug(f'{response.headers}\n')
			#logger.debug(f'{response.url}')
			response.raise_for_status() # Check for HTTP errors

			logger.info(f"\x1b[38;5;26mMaximo login successful, status code: {response.status_code}\n")
		
		except requests.exceptions.HTTPError as http_err:
			logger.error(f"HTTP error occurred during login: {http_err}")
			raise LoginFailed(http_err)
		except requests.exceptions.ConnectionError as conn_err:
			logger.error(f"Connection error occurred during login: {conn_err}")
			raise LoginFailed(conn_err)
		except requests.exceptions.Timeout as timeout_err:
			logger.error(f"Timeout error occurred during login: {timeout_err}")
			raise LoginFailed(timeout_err)
		except requests.exceptions.RequestException as req_err:
			logger.error(f"An unexpected error occurred during login: {req_err}")
			raise LoginFailed(req_err)

	# Request the server for a logout and close client side session
	def close(self):
		if hasattr(self, 'session') and self.session:
			logger.info("\x1b[38;5;26mClosing MaximoQuerier connection...")

			try:
				# Attempt to perform logout
				response = self.session.get(self.logout_url)
				logger.debug(f'{response.status_code}\n')
				logger.debug(f'{response.text}\n')
				logger.debug(f'{response.headers}\n')
				response.raise_for_status() # Check for HTTP errors

				# Check if the logout was successful
				if response.status_code == 200:
					logger.info("\x1b[38;5;26mLogged out from Maximo successfully")
				else:
					logger.warning(f"Failed to log out from Maximo, status code: {response.status_code}")

			except requests.exceptions.HTTPError as http_err:
				logger.error(f"HTTP error during logout: {http_err}")
			except requests.exceptions.ConnectionError as conn_err:
				logger.error(f"Connection error during logout: {conn_err}")
			except requests.exceptions.Timeout as timeout_err:
				logger.error(f"Timeout during logout: {timeout_err}")
			except requests.exceptions.RequestException as req_err:
				logger.error(f"General error during logout: {req_err}")
			except Exception as e:
				logger.error(f"Unexpected error during logout: {e}")
			finally:
				# Close the session in all cases
				self.session.close()
				# Save query_history into ./json_dumps file
				self.dump()
		else:
			if not self.query_from_history: logger.warning("Session object is not available or already closed.")

	# Query work order, input parameter is SOT/LT number, returns dict with SOT/LT data or None if failed to fetch.
	def query(self, key_value: str) -> dict:
		response = None
		if not self.query_from_history:
			query_payload = {'oslc.where': f'{self._key}="{key_value}" and siteid="{self._siteid}"'}

			try:
				# This request automatically uses the session token or cookie obtained during login
				query_response = self.session.post(self.query_url, data=query_payload)
				query_response.raise_for_status()  # Check for HTTP errors
				
				query_results = query_response.json()['member']

				if len(query_results) == 0:
					logger.debug("Query found no work order")
				else:
					if len(query_results) > 1:
						logger.warning("Query found multiple work orders")

					response = self.session.get(query_results[0]['href'])
					response.raise_for_status()
					response = response.json()
					if response[f'{self._key}'] not in self.query_history: self.query_history[response[f'{self._key}']] = response

			except requests.exceptions.HTTPError as http_err:
				logger.error(f"HTTP error occurred: {http_err}")
			except requests.exceptions.ConnectionError as conn_err:
				logger.error(f"Connection error occurred: {conn_err}")
			except requests.exceptions.Timeout as timeout_err:
				logger.error(f"Timeout error occurred: {timeout_err}")
			except requests.exceptions.RequestException as req_err:
				logger.error(f"Request error occurred: {req_err}")
		elif key_value in self.query_history:
			response = self.query_history[key_value]
		else:
			logger.critical(f"key {key_value} not in MaximoQuerier.query_history")

		return response

	# Save query history to be loaded and used at a later time
	def dump(self):
		logger.info(f"Saving query history to {self.dump_file}")

		try:
			# check if dump directory exists
			if not self.dump_directory.exists(): dump_directory.mkdir()
			# backup dump file
			if self.dump_file.exists(): shutil.copy(self.dump_file, self.dump_backup)

			# Open the file and serialize query_history directly to the file
			with open(self.dump_file, 'w') as file:
				json.dump(self.query_history, file, indent=4)

		except TypeError as e:
			logger.warning(f"Error: Unable to serialize object (type error) - {e}")
		except OverflowError as e:
			logger.warning(f"Error: Number too large to serialize - {e}")
		except ValueError as e:
			logger.warning(f"Error: Invalid value found during serialization - {e}")
		except Exception as e: # Catch-all for any other unexpected exceptions
			logger.warning(f"An unexpected error occurred: {e}")

	# Load past query history into self.query_history
	def load(self):
		try:
			# Open the file and load the JSON data
			with open(self.dump_file, 'r') as file:
				data = json.load(file)
			
			# Optionally, update self.query_history with the loaded data
			self.query_history = data

		except FileNotFoundError as e:
			logger.critical(f"Error: File not found - {e}")
			raise HistoryLoadFailed(e)
		except json.JSONDecodeError as e:
			logger.critical(f"Error: Failed to decode JSON - {e}")
			raise HistoryLoadFailed(e)
		except Exception as e:  # Catch-all for any other unexpected exceptions
			logger.critical(f"An unexpected error occurred: {e}")
			raise HistoryLoadFailed(e)

	# Context Manager __enter__ method
	def __enter__(self):
		return self # Return the object to be used within the "with" block

	# Context Manager __exit__ method
	def __exit__(self, exc_type, exc_value, traceback):
		self.close()

class LoginFailed(Exception):
	def __init__(self, message: str = None):
		if message == None: message = "Maximo login failed."
		else:				message = f"Maximo login failed. {message}"
		super().__init__(message)

class HistoryLoadFailed(Exception):
	def __init__(self, message: str = None):
		if message == None: message = "Failed to load query history."
		else:				message = f"Failed to load query history. {message}"
		super().__init__(message)

# if __name__ == '__main__':
# 	with MaximoQuerier(query_from_history=False) as querier:
# 		for sot in ['2024080726', '2022074735', '2024080528', '2020152931', '2024124632', '2023016734', '2024007443', '2024007442', '2024117886', '2024117918']:#, '2024117886', '2024117918', '2024117886', '2024117918', '2024041764', '2023099282', '2023099287', '2023099292', '2023099302', '2023099307']:
# 			response = querier.query(sot)
# 			logger.info(f"{response['status_description'] if response and 'status_description' in response else response}")
# 		logger.info("")
