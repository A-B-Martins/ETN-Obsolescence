import pyodbc, re, json
import pandas as pd
from datetime import datetime
from dateutil.relativedelta import relativedelta
from pathlib import Path
from scripts.formatted_logger import LoggingLevel, get_logger

logger = get_logger(LoggingLevel.DEBUG, "py.utils")

class Table():
	def __init__(self, headers, rows):
		"""
		Converts a list of headers and a list of tuples (rows) into a dictionary
		where each key is a column header and the value is a list of column values.

		:param headers: List of column headers
		:param rows: List of tuples, where each tuple represents a row
		:return: Dictionary with column headers as keys and lists of column values as values
		"""
		if not headers or not rows:
			raise ValueError("headers and rows must not be empty.")

		# Ensure row length matches headers length
		if any(len(row) != len(headers) for row in rows):
			raise ValueError("Each row must have the same number of elements as headers.")
		
		self.dict = {header: [row[i] for row in rows] for i, header in enumerate(headers)}
		self.len = len(rows)

	def row(self, i:int=None, j:int=None):
		rows = []

		if i is None:
			i = 0
			if j is None:
				j = self.len
			else:
				j += 1
		elif j is None:
			j = i+1
		else:
			j += 1
		
		for row in range(i, j):
			rows.append({header: self.dict[header][row] for header in self.dict.keys()})

		return rows

	# Adds new column, do nothing if column already exists
	def add_column(self, header:str, row_values:list):
		if self.len != (row_values_len := len(row_values)):
			logger.critical(f"Header {header} length ({row_values_len}) does not match db.len {self.len}")

		if header not in self.dict:
			self.dict[header] = row_values

class MDE():
	def __init__(self):
		self.mde_file_path = r"C:\ProgramData\Config_A2\CONFIGURACAO_2.mde"

		conn_str = (
			r"DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};"
			r"DBQ=" + self.mde_file_path + ";"
		)

		try:
			self.conn = pyodbc.connect(conn_str)
			self.cursor = self.conn.cursor()
		except pyodbc.Error as e:
			print("Database error at __init__:", e)
		finally:
			if 'conn' in locals():
				self.conn.close()

	def __enter__(self):
		return self

	def __exit__(self, exc_type, exc_value, traceback):
		logger.info("\x1b[38;5;26mClosing Access connection")
		self.close()
		logger.info("\x1b[38;5;26mAccess closed successfully")

	# def __del__(self):
	# 	self.close()

	def close(self):
		if self.conn: self.conn.close()

	def list_tables(self, print_tables:bool=True):
		tables_list = []

		try:
			# Get all table names
			tables = self.cursor.tables(tableType='TABLE')

			for table in tables:
				tables_list.append(table.table_name)
				if print_tables:
					print(table.table_name)

			return tables_list

		except pyodbc.Error as e:
			print("Database error at list_tables():", e)

		return None

	def list_views(self, print_tables:bool=True):
		views_list = []

		try:
			# Get all table names
			views = self.cursor.tables(tableType='VIEW')

			for view in views:
				views_list.append(view.table_name)
				if print_tables:
					print(view.table_name)

			return views_list

		except pyodbc.Error as e:
			print("Database error at list_views():", e)

		return None

	def get_table(self, table:str, query:str=None):
		results = None
		try:
			self.cursor.execute(f"SELECT * FROM {table}" if query is None else query)
			column_names = [column[0] for column in self.cursor.description]
			results = self.cursor.fetchall()
			results = Table(column_names, results)

		except pyodbc.Error as e:
			# print("Database error at get_rows():", e)
			raise pyodbc.Error(e)

		return results

	def call_view(self, view, parameters=None):
		columns, data = self.execute_access_query(view, parameters)
		results = Table(columns, data)
		return results

	def execute_access_query(self, view_name, parameters=None):
		"""
		Execute a parameterized Access query/view as a stored procedure.
		
		Args:
			cursor: pyodbc cursor object
			view_name (str): Name of the Access view/query
			parameters (list, optional): List of parameters to pass to the query
			
		Returns:
			tuple: (column_names, results) where:
				- column_names: List of column names
				- results: List of result rows
				
		Example:
			# Single parameter
			columns, data = execute_access_query(cursor, "PSI_CONS_REGISTRO", [123])
			
			# Multiple parameters
			columns, data = execute_access_query(cursor, "MY_VIEW", ["param1", 456, "2023-01-01"])
			
			# No parameters
			columns, data = execute_access_query(cursor, "SIMPLE_VIEW")
		"""
		
		# Handle case with no parameters
		if parameters is None or len(parameters) == 0:
			sql = f"{{CALL {view_name}()}}"
			self.cursor.execute(sql)
		else:
			# Create placeholders for parameters
			placeholders = ", ".join(["?"] * len(parameters))
			sql = f"{{CALL {view_name}({placeholders})}}"
			
			# Convert single parameter to tuple if needed
			if len(parameters) == 1:
				params_tuple = (parameters[0],)
			else:
				params_tuple = tuple(parameters)
				
			self.cursor.execute(sql, params_tuple)
		
		# Get column names
		column_names = [column[0] for column in self.cursor.description]
		
		# Get results
		results = self.cursor.fetchall()
		
		return column_names, results

	def execute_access_query_as_dict(self, view_name, parameters=None):
		"""
		Execute a parameterized Access query and return results as dictionaries.
		
		Args:
			cursor: pyodbc cursor object
			view_name (str): Name of the Access view/query
			parameters (list, optional): List of parameters to pass to the query
			
		Returns:
			list: List of dictionaries, where each dict represents a row
				  with column names as keys
				  
		Example:
			# Returns: [{'col1': 'value1', 'col2': 'value2'}, {...}]
			results = execute_access_query_as_dict(cursor, "PSI_CONS_REGISTRO", [123])
			
			for row in results:
				print(f"Column1: {row['column1']}, Column2: {row['column2']}")
		"""
		
		column_names, results = self.execute_access_query(view_name, parameters)
		
		# Convert to list of dictionaries
		dict_results = []
		for row in results:
			row_dict = dict(zip(column_names, row))
			dict_results.append(row_dict)
		
		return dict_results

def read_excel(file, headers, usecols):
	headers = headers
	# df = pd.read_excel(file, sheet_name=sheet_name, skiprows=1, usecols="H, Q", header=None, names=headers)
	df = pd.read_excel(file, skiprows=1, usecols=usecols, header=None, names=headers)
	rows_list = [tuple(row) for row in df.values.tolist()]
	table = Table(headers, rows_list)
	return table

class Classcrit:
	def __init__(self, mx_db):
		self.mx_db = mx_db
		self.log = []

	def close(self):
		path = f"{Path(__file__).resolve().parent.parent}/data_dump/error_log.json"
		with open(path, 'w') as file:
			json.dump(self.log, file, indent=4)

	def check_classcrit(self, config_data, key:str='DSISTEMA'):
		def query_list(kks_list, classcrit):
			# logger.debug(f"{kks}: {kks_list}")
			
			for kks_i in kks_list:
				response = self.mx_db.query(kks_i)
				
				if response:
					if classcrit == "None":
						classcrit = int(response['mxealclasscrit'])
					else:
						classcrit = classcrit if classcrit < int(response['mxealclasscrit']) else int(response['mxealclasscrit'])
					
					# logger.debug(f"{kks_i}: {classcrit}\n")

			return classcrit

		classcrit = "None"
		is_none = True
		
		if config_data[key] is not None:
			kks = re.sub(r"\s", "", config_data[key])

			is_none = re.match(
				r"(?i)(?:\s*[,]\s*)|(?:\s*NA\s*)|(?:\w*\s*[n]+\s*[áaàâã]+\s*[o]+\s*[e]+\s*[x]+\s*[i]+\s*[s]+\s*[t]+\s*[e]+)",
				kks
			)

			is_none2 = re.fullmatch(
				r"\d+\.*\d*",
				kks
			)

			is_none = is_none or is_none2

			is_varios = re.findall(
				r"(?i)\s*[v]+\s*[áaàâã]+\s*[r]+\s*[i]+\s*[o]+\s*[s]+\s*",
				kks
			)

		if not is_none:
			if not is_varios:
				try:
					response = self.mx_db.query(kks)
					
					if not response:
						# for fn in [self.pattern3, self.pattern2, self.pattern1]:
						for fn in [self.pattern2, self.pattern4, self.pattern5, self.pattern6, self.pattern1, self.pattern7, self.pattern8, self.pattern9]:
							kks_list_full, kks_list_short=fn(kks)
							
							if kks_list_full:
								classcrit = query_list(kks_list_full, classcrit)
								if classcrit != "None": break

							if kks_list_short:
								classcrit = query_list(kks_list_short, classcrit)
								if classcrit != "None": break

						if classcrit == "None": raise TypeError
					else:
						classcrit = response["mxealclasscrit"]

					classcrit = str(classcrit)
				
				except TypeError as e:
					# logger.debug(f"{config_data[key]}: {e}")
					classcrit = "ERROR!"
					self.log.append(config_data[key])
			else:
				classcrit = "vários"
		else:
			pass
			# logger.debug(f"{config_data[key]}: System field is None")

		if classcrit in ["None", "vários", "ERROR!"]: classcrit = "NA"
		return classcrit

	# AAANNCLNNN/XXXX -> AAANNCLNNN

	# (N)AAANN/NNAANNN/NNN-[X/X]*
	def pattern1(self, text):
		# regex pattern: 
		# - Any three letters: (\w{3})
		# - Any two digits followed by optional series of two digit numbers separated by "/": (\d{2}(?:[/]\d{2})*)
		# - Any two letters: (\w{2})
		# - Any three digits followed by optional series of three digit numbers separated by "/": (\d{3}(?:[/]\d{3})*)
		pattern = r"(?i)^([0-9]?[a-z]{3})([0-9]{2}(?:[/][0-9]{2})*)([a-z]{2})([0-9]{3}(?:[/][0-9]{3})*)(?:([-]+)([a-z0-9]{2,3}(?:[/][a-z0-9]{2,3})*))?$"

		match = re.match(pattern, text)
		if match:
			prefix = match.group(1)  # Extract the three-letter prefix
			numbers_2digit = match.group(2).split('/') if match.group(2) else ['']  # Two-digit numbers
			letters = match.group(3)  # Two-letter segment
			numbers_3digit = match.group(4).split('/') if match.group(4) else ['']  # Three-digit numbers
			dash = match.group(5)
			postfix = match.group(6).split('/') if match.group(6) else [''] # One letter and two digit postfix

			result = ([f"{prefix}{num2}{letters}{num3}{'-'+pos if pos else ''}" for num2 in numbers_2digit for num3 in numbers_3digit for pos in postfix], [f"{prefix}{num2}{letters}{num3}" for num2 in numbers_2digit for num3 in numbers_3digit])

		else:
			result = (None, None)

		return result

	# (N)AAANNAANNN(A)#XXXX -> (N)AAANNAANNN(A)/XXXX
	def pattern2(self, text):
		pattern = r"(?i)^([0-9]?[a-z]{3}[0-9]{2}[a-z]{2}[0-9]{3}[a-z]?)([#][a-z0-9]*)(\([a-z0-9]*\))?$"

		match = re.match(pattern, text)
		if match:
			if len(match.group(2)) <= 6:
				result = ([re.sub(r"[#]", "/", f"{match.group(1)}{match.group(2)}")], [match.group(1)])
			else:
				result = ([match.group(1)], None)
		else:
			result = (None, None)

		return result

	# AAANNAANNN-[AN.]* -> AAANNGSNNN, AAANNAANNN
	def pattern5(self, text):
		pattern = r"(?i)^([a-z]{3}[0-9]{2})([a-z]{2})([0-9]{3})([\-][a-z0-9\.\,\-/]*)$"

		match = re.match(pattern, text)
		if match:
			return ([f"{match.group(1)}GS{match.group(3)}"], [f"{match.group(1)}{match.group(2)}{match.group(3)}"])
		else:
			return (None, None)

	# (N)AAANN.A-ANN -> (N)AAANN.A
	def pattern6(self, text):
		pattern = r"(?i)^(\d?\w{3}\d{2})(\.\w)(\d{1,3})?([\-]+[a-z0-9\.\,\-/]*)?$"

		match = re.match(pattern, text)
		if match:
			g1=match.group(1)
			g2=match.group(2)
			g3=match.group(3)
			# g4=match.group(4)
			return ([f"{g1}{g2}{g3.zfill(3) if g3 else ''}"], [f"{g1}{g2}", g1])
		else:
			return (None, None)

	# (N)AAANN-XX* -> (N)AAANN
	def pattern7(self, text):
		pattern = r"(?i)^(\d?\w{3}\d{2})([\-]+[a-z0-9\.\,\-/]*)?$"

		match = re.match(pattern, text)
		if match:
			return ([f"{match.group(1)}"], None)
		else:
			return (None, None)

	# NAAA
	def pattern4(self, text):
		pattern = r"(?i)^([0-9]*)([a-z]{3})$"

		match = re.match(pattern, text)
		if match:
			return ([match.group(2)], None)

		return (None, None)

	def pattern8(self, text):
		pattern_a = r"(?i)[0-9]?[a-z]{3}[0-9]{2}[a-z]{2}[0-9]{3}(?:[a-z])?"
		pattern_b = r"(?i)[a-z]{3}[0-9]{2}[a-z]{2}[0-9]{3}"

		match_a = re.findall(pattern_a, text)
		match_b = re.findall(pattern_b, text)

		return (match_a if match_a else None, match_b if match_b else None)

	def pattern9(self, text):
		pattern = r"(?i)[a-z]{2,3}(?:[0-9]{2})?"

		match = re.findall(pattern, text)
		return (match if match else None, None)

def verify_tables():
	with MDE() as db:
		_views=db.list_views(False)
		tables=db.list_tables(False)

		# views = {}
		# for view in [*tables, *_views]:
		# 	if True or view.find("") != -1:
		# 		logger.info(f"Fetching {view}")
				
		# 		try:
		# 			rows = db.get_table(view)
		# 		except (pyodbc.Error, ValueError) as e:
		# 			params = get_query_parameters(db.cursor, view)
		# 			print_params(view, params)
		# 			logger.debug("")
				
		# 		if rows is not None and rows.len >= 960 and rows.len <= 970:
		# 			views[view] = rows

		# print_results(views, 0)

		# params = get_query_parameters(db.cursor, "PSI_CONS_REGISTRO")
		# print(f"Required parameters: {[p['name'] for p in params]}")

	return (_views, tables)

def get_month_year_string(offset=0):
	now = datetime.now() + relativedelta(months=offset)
	month_num = now.strftime("%m")     # Two-digit month
	year_num = now.strftime("%y")      # Gets last two digits of the year
	return f"{month_num}/{year_num}"

def get_month_year_list(start_date, end_date):
	"""
	Generate a list of strings in format 'mm/yy' for every month between two dates.
	
	Args:
		start_date (datetime.datetime): Start date
		end_date (datetime.datetime): End date
	
	Returns:
		list: List of strings in format 'mm/yy'
	"""
	# Ensure start_date is before end_date
	if start_date > end_date:
		start_date, end_date = end_date, start_date
	
	# Normalize to first day of month for both dates
	current = start_date.replace(day=1)
	end = end_date.replace(day=1)
	
	result = []
	
	while current <= end:
		# Format as mm/yy (zero-padded month, 2-digit year)
		month_year_str = current.strftime("%m/%y")
		result.append(month_year_str)
		
		# Move to next month
		current += relativedelta(months=1)
	
	return result

def get_month_year_list_offset(start_date, months):
	"""
	Generate a list of 'mm/yy' strings starting from the given date and spanning
	the specified number of months (inclusive of start month).
	
	Args:
		start_date (datetime.datetime): The reference date
		months (int): Number of months to include (can be negative or positive).
					 The list always includes the start_date's month.
					 If months=0, returns only the current month.
					 If months > 0, includes future months.
					 If months < 0, includes past months.
	
	Returns:
		list: List of strings in format 'mm/yy'
	
	Examples:
		months=-11 → current month + 11 previous months (12 total)
		months=3  → current month + 3 next months (4 total)
	"""
	# Normalize to first day of the month for consistency
	current = start_date.replace(day=1)
	
	result = []
	
	if months >= 0:
		# Include current month and next 'months' months
		for i in range(months + 1):
			date = current + relativedelta(months=i)
			result.append(date.strftime("%m/%y"))
	else:
		# months < 0: Include current month and previous |months| months
		for i in range(abs(months) + 1):
			date = current - relativedelta(months=abs(months) - i)
			result.append(date.strftime("%m/%y"))
	
	return result

def check_psi(db, psi_list:list):
	psi_results = {}
	
	for psi in psi_list:
		q=db.call_view("PSI_CONS_REGISTRO", [str(psi).strip()]).row()[0]
		psi_results[psi] = {'DESCRITEM': q['DESCRITEM'], 'RAZAOSUB': q['RAZAOSUB']}

	with open(f'{Path(__file__).resolve().parent.parent}/output/psi_results.json', 'w', encoding='utf-8') as file:
		json.dump(psi_results, file, indent="\t", ensure_ascii=False)
		print("Data updated successfully at ./output/psi_results.json")
