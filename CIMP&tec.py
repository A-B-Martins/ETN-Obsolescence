import os
import shutil
import pandas as pd
import re

def merge_spreadsheets(file_a, file_b, output_file):
	"""
	Merge two spreadsheets based on numeric values extracted from formatted strings.
	
	Parameters:
	file_a (str): Path to spreadsheet A (has 3 columns with simple numbers in col A)
	file_b (str): Path to spreadsheet B (has formatted strings like 'PMI 1029.32' in col D)
	output_file (str): Path for the output spreadsheet
	"""
	# Read both spreadsheets, skipping the first row as headers
	df_a = pd.read_excel(file_a, skiprows=1, header=None, names=['A', 'B', 'C'])
	# Only read the relevant column D from sheet B
	df_b = pd.read_excel(file_b, skiprows=1, header=None, usecols=[3], names=['D'])
	
	# Extract numbers from column D in sheet B using regular expression
	def extract_number(value):
		if pd.isna(value):
			return None
		# Pattern: 3 letters, space, then decimal number
		match = re.search(r'^[A-Za-z]{3} (\d+\.?\d*)$', str(value))
		return float(match.group(1)) if match else None
	
	# Apply extraction and clean B data
	df_b['extracted_number'] = df_b['D'].apply(extract_number)
	df_b_clean = df_b.dropna(subset=['extracted_number']).copy()
	
	# Get unique numbers from both sources
	numbers_from_a = set(df_a['A'].dropna().unique())
	numbers_from_b = set(df_b_clean['extracted_number'].unique())
	
	# Create the output DataFrame
	result_rows = []
	
	# Add rows from A that have matching numbers in B
	for _, row in df_a.iterrows():
		if pd.notna(row['A']) and row['A'] in numbers_from_b:
			result_rows.append({
				'A': row['A'],
				'B': row['B'],
				'C': row['C']
			})
	
	# Add rows from B that don't exist in A (only fill column A)
	for number in numbers_from_b:
		if number not in numbers_from_a:
			result_rows.append({
				'A': number,
				'B': None,
				'C': None
			})
	
	# Create the final DataFrame
	result_df = pd.DataFrame(result_rows)
	
	# Remove any potential duplicates
	result_df = result_df.drop_duplicates(subset=['A', 'B', 'C']).reset_index(drop=True)
	
	# Save to output file with original headers from sheet A
	# First, read the actual headers from sheet A
	original_headers = pd.read_excel(file_a, nrows=0).columns.tolist()
	
	with pd.ExcelWriter(output_file) as writer:
		# Write headers
		pd.DataFrame([original_headers]).to_excel(writer, sheet_name='Sheet1', index=False, header=False)
		# Write data
		result_df.to_excel(writer, sheet_name='Sheet1', startrow=1, index=False, header=False)
	
	print(f"Output saved to {output_file}")
	# print(f"Total rows: {len(result_df)}")
	# print(f"Rows from A: {len([r for r in result_rows if pd.notna(r['B'])])}")
	# print(f"New rows from B: {len([r for r in result_rows if pd.isna(r['B'])])}")
	
	return result_df

# Alternative version if you want to preserve the original header reading
def merge_spreadsheets_simple(file_a, file_b, output_file):
	"""
	Simplified version that assumes you know the header names
	"""
	# Read data (skip headers)
	df_a = pd.read_excel(file_a, skiprows=1, header=None, names=['A', 'B', 'C'])
	df_b = pd.read_excel(file_b, skiprows=1, header=None, usecols=[3], names=['D'])
	
	# Extract numbers from B
	def extract_number(value):
		if pd.isna(value):
			return None
		match = re.search(r'^[A-Za-z]{3} (\d+\.?\d*)$', str(value))
		return float(match.group(1)) if match else None
	
	df_b['extracted_number'] = df_b['D'].apply(extract_number)
	valid_b_numbers = df_b['extracted_number'].dropna().unique()
	
	# Create result
	result_rows = []
	
	# Add matching rows from A
	a_numbers = set()
	for _, row in df_a.iterrows():
		if pd.notna(row['A']):
			a_numbers.add(row['A'])
			if row['A'] in valid_b_numbers:
				result_rows.append({
					'A': row['A'],
					'B': row['B'], 
					'C': row['C']
				})
	
	# Add new rows from B (only column A filled)
	for number in valid_b_numbers:
		if number not in a_numbers:
			result_rows.append({
				'A': number,
				'B': None,
				'C': None
			})
	
	# Create DataFrame and save
	result_df = pd.DataFrame(result_rows)
	
	# Write with headers (read original headers)
	with pd.ExcelWriter(output_file) as writer:
		# Write header row
		header_df = pd.read_excel(file_a, nrows=0)
		header_df.to_excel(writer, index=False)
		# Write data
		result_df.to_excel(writer, startrow=1, index=False, header=False)
	
	return result_df

# Usage example:
# result = merge_spreadsheets('spreadsheet_a.xlsx', 'spreadsheet_b.xlsx', 'output.xlsx')

def backup_and_merge():
	"""Backup the original file and then run the merge operation"""
	
	# Define file paths
	config_file = './input/CIMP & tech CONFIG.xls'
	backup_file = './input/CIMP & tech old.xlsx'
	original_file = './input/CIMP & tech.xlsx'
	output_file = './input/CIMP & tech.xlsx'
	
	# Create backup copy
	try:
		if os.path.exists(original_file):
			shutil.copy2(original_file, backup_file)
			print(f"✅ Backup created successfully: {backup_file}")
		else:
			print(f"⚠️  Original file not found: {original_file}")
	except Exception as e:
		print(f"❌ Error creating backup: {e}")
		return
	
	# Run your existing merge function
	try:
		result = merge_spreadsheets(backup_file, config_file, output_file)
		print(f"✅ Merge operation completed successfully")
		return result
	except Exception as e:
		print(f"❌ Error during merge operation: {e}")
		raise

if __name__ == "__main__":
	result = backup_and_merge()