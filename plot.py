#!/usr/bin/env python3

import math
import os
import json

from datetime import datetime
from dateutil.relativedelta import relativedelta

from matplotlib.gridspec import GridSpec
from matplotlib.ticker import MaxNLocator
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.dates as mdates
import numpy as np
import matplotlib.cm as cm

from scripts.utils import get_month_year_list_offset

def generate_individual_pie_charts(data_dict, color_map=None, figsize=(6, 6), two_pointer=False, labels_graph={}, labels_legend={}, bg_color=None):
	# Get most recent month's data
	data_dict = data_dict[sorted([datetime.strptime(d, "%m/%y") for d in data_dict.keys()])[-1].strftime("%m/%y")]

	# Get current date in mm/yy format for timestamp
	current_date = (datetime.now() - relativedelta(months=1)).strftime("%m/%y")

	# Create output directories
	os.makedirs('output', exist_ok=True)
	os.makedirs('output/criticidade', exist_ok=True)

	all_keys = set()
	for sub_dict in data_dict.values():
		all_keys.update(sub_dict.keys())
	all_keys = sorted(list(all_keys))

	if color_map is None:
		colors = plt.cm.Set3.colors
		color_map = {key: colors[i % len(colors)] for i, key in enumerate(all_keys)}

	# Determine if background should be transparent
	transparent = bg_color is None or bg_color == 'none' or bg_color == 'transparent'

	for key, sub_dict in data_dict.items():
		fig, ax = plt.subplots(figsize=figsize)
		
		if not transparent:
			fig.patch.set_facecolor(bg_color)
			ax.set_facecolor(bg_color)
		else:
			fig.patch.set_alpha(0)  # Make figure background transparent
			ax.set_alpha(0)         # Make axes background transparent

		labels = list(sub_dict.keys())
		values = list(sub_dict.values())
		colors_for_pie = [color_map.get(label, '#888888') for label in labels]
		total = sum(values)

		combined = list(zip(labels, values, colors_for_pie))
		if two_pointer:
			combined.sort(key=lambda x: x[1], reverse=True)
			rearranged = []
			left, right = 0, len(combined) - 1
			while left <= right:
				rearranged.append(combined[left])
				if left != right:
					rearranged.append(combined[right])
				left += 1
				right -= 1
		else:
			rearranged = sorted(combined, key=lambda x: x[0])

		labels = [item[0] for item in rearranged]
		values = [item[1] for item in rearranged]
		colors_for_pie = [item[2] for item in rearranged]

		wedges, texts = ax.pie(
			values,
			colors=colors_for_pie,
			startangle=90,
			counterclock=False,
			labels=[labels_graph.get(label, label) for label in labels],
			labeldistance=1.0,
			textprops={'fontsize': 9, 'fontweight': 'bold', 'color': 'black'},
			rotatelabels=True
		)

		for wedge, val in zip(wedges, values):
			angle = (wedge.theta2 + wedge.theta1) / 2
			x = math.cos(math.radians(angle))
			y = math.sin(math.radians(angle))
			ax.text(
				x * 0.85, y * 0.85, str(val),
				ha='center', va='center',
				fontsize=9, fontweight='bold', color='#180533'
			)

		ax.set_title(f'{key}\nTotal: {total}', fontsize=14, fontweight='bold', pad=28)

		# Add date text to bottom right corner of specific pie charts
		if key in ["ETOs Respondidos", "MPs Ativas", "PSIs Instaladas"]:
			fig.text(0.95, 0.02, current_date, 
					 fontsize=10, ha='right', va='bottom',
					 fontweight='bold', color='#180533')

		plt.tight_layout()
		
		# Save with transparency if requested
		fig.savefig(f'./output/criticidade/{key}.png', dpi=300, 
				   transparent=transparent, bbox_inches='tight')
		plt.close(fig)

	# Generate two separate legends
	legend_elements = [
		plt.Rectangle((0, 0), 1, 1, facecolor=color_map.get(k, '#888888'), label=labels_legend.get(k, k))
		for k in all_keys
	]
	
	# Vertical legend (single column)
	fig, ax = plt.subplots(figsize=(3, max(2, len(all_keys) * 0.3)))
	
	if not transparent:
		fig.patch.set_facecolor(bg_color)
	else:
		fig.patch.set_alpha(0)
	
	ax.axis('off')
	ax.legend(
		handles=legend_elements,
		loc='center',
		fontsize=10,
		title='Criticidade',
		title_fontsize=12,
		frameon=False,
		ncol=1
	)
	fig.tight_layout()
	fig.savefig('./output/criticidade/legenda_vertical.png', dpi=300, 
			   bbox_inches='tight', transparent=transparent)
	plt.close(fig)
	
	# Horizontal legend (2 rows) with reduced padding
	fig, ax = plt.subplots(figsize=(8, 1.5))
	
	if not transparent:
		fig.patch.set_facecolor(bg_color)
	else:
		fig.patch.set_alpha(0)
	
	ax.axis('off')
	legend = ax.legend(
		handles=legend_elements,
		loc='center',
		fontsize=10,
		title='Criticidade',
		title_fontsize=12,
		frameon=False,
		ncol=max(1, len(all_keys) // 2)
	)
	fig.subplots_adjust(left=0.05, right=0.95, top=0.7, bottom=0.3)
	fig.savefig('./output/criticidade/legenda_horizontal.png', dpi=300, 
			   bbox_inches='tight', transparent=transparent)
	plt.close(fig)

	print(f"Saved {len(data_dict)} plots to ./output/criticidade/")

def generate_combined_pie_chart_with_obs(data_dict, color_map=None, figsize=(15, 10), two_pointer=False, 
							   labels_graph={}, labels_legend={}, obs_text=None, obs_title="OBS"):
	# Get most recent month's data
	data_dict = data_dict[sorted([datetime.strptime(d, "%m/%y") for d in data_dict.keys()])[-1].strftime("%m/%y")]
	num_charts = len(data_dict)

	# Collect all unique labels for legend
	all_keys = set()
	for sub_dict in data_dict.values():
		all_keys.update(sub_dict.keys())
	all_keys = sorted(list(all_keys))

	if color_map is None:
		colors = plt.cm.Set3.colors
		color_map = {key: colors[i % len(colors)] for i, key in enumerate(all_keys)}

	# Set up the figure and grid
	fig = plt.figure(figsize=figsize)
	gs = gridspec.GridSpec(2, 3, figure=fig)
	positions = [
		(0, 0), (0, 1),
		(1, 0), (1, 1),
		(0, 2),  # Center-right position for the fifth chart
	]

	axes = [fig.add_subplot(gs[r, c]) for r, c in positions[:num_charts]]

	for i, (key, sub_dict) in enumerate(data_dict.items()):
		ax = axes[i]

		labels = list(sub_dict.keys())
		values = list(sub_dict.values())
		colors_for_pie = [color_map.get(label, '#888888') for label in labels]

		total = sum(values)
		combined = list(zip(labels, values, colors_for_pie))

		if two_pointer:
			combined.sort(key=lambda x: x[1], reverse=True)
			rearranged = []
			left, right = 0, len(combined) - 1
			while left <= right:
				rearranged.append(combined[left])
				if left != right:
					rearranged.append(combined[right])
				left += 1
				right -= 1
		else:
			rearranged = sorted(combined, key=lambda x: x[0])

		labels = [item[0] for item in rearranged]
		values = [item[1] for item in rearranged]
		colors_for_pie = [item[2] for item in rearranged]

		wedges, texts = ax.pie(
			values,
			colors=colors_for_pie,
			startangle=90,
			counterclock=False,
			labels=[labels_graph.get(label, label) for label in labels],
			labeldistance=1.0,
			textprops={'fontsize': 9, 'fontweight': 'bold', 'color': 'black'},
			rotatelabels=True
		)

		for wedge, val in zip(wedges, values):
			angle = (wedge.theta2 + wedge.theta1) / 2
			x = math.cos(math.radians(angle))
			y = math.sin(math.radians(angle))
			ax.text(
				x * 0.85, y * 0.85, str(val),
				ha='center', va='center',
				fontsize=9, fontweight='bold', color='#180533'
			)

		ax.set_title(f'{key}\nTotal: {total}', fontsize=14, fontweight='bold', pad=28)

	# Create nested gridspec for legend cell
	legend_gs = gridspec.GridSpecFromSubplotSpec(2, 1, subplot_spec=gs[1, 2], height_ratios=[0.7, 0.3])

	# Create legend in top section
	legend_ax = fig.add_subplot(legend_gs[0])
	legend_ax.axis('off')
	legend_elements = [
		plt.Rectangle((0, 0), 1, 1, facecolor=color_map.get(key, '#888888'), label=labels_legend.get(key, key))
		for key in all_keys
	]

	legend_ax.legend(
		handles=legend_elements,
		loc='center',
		fontsize=10,
		title='Criticidade',
		title_fontsize=12,
		frameon=False
	)

	# Create OBS section in bottom section
	obs_ax = fig.add_subplot(legend_gs[1])
	obs_ax.axis('off')
	
	if obs_text:
		# Add centered title
		obs_ax.text(
			0.5, 0.95,  # Top-center position
			obs_title,
			ha='center',
			va='top',
			fontsize=12,
			# fontweight='bold',
			transform=obs_ax.transAxes
		)
		
		# Prepare observation text (accept list or string)
		body = obs_text if isinstance(obs_text, str) else "\n".join(obs_text)
		
		# Add left-aligned body text
		obs_ax.text(
			0.05, 0.85,  # Left-aligned position (5% from left, 85% from bottom)
			body,
			ha='left',
			va='top',
			fontsize=10,
			# fontstyle='italic',
			color='black',
			transform=obs_ax.transAxes
		)

	plt.tight_layout()
	
	os.makedirs('output', exist_ok=True)
	fig.savefig('./output/Obsolescência Criticidade.png', dpi=300, bbox_inches='tight')
	plt.close(fig)
	
	print("Plot saved to ./output/Obsolescência Criticidade.png")

	return fig

def plot_trend(data_dict, history_dict, num_months=12):
	"""
	Plots a line graph with consistent category colors using Matplotlib's default cycle.
	
	Args:
		data_dict (dict): Current data {date: {category: {sub_key: value}}}
		history_dict (dict): Historical data (same structure)
		num_months (int): Number of months to display (default: 12)
	"""
	# Generate date strings for lookups (mm/yy format)
	date_strings = get_month_year_list_offset(start_date=datetime.now() - relativedelta(months=1), months=-num_months + 1)
	selected_dates = [datetime.strptime(d, "%m/%y") for d in date_strings]
	
	# Collect all categories (ignoring "PSI")
	categories = set()
	for date_str in date_strings:
		if date_str in data_dict:
			categories.update(cat for cat in data_dict[date_str] if cat != "PSIs Instaladas")
		if date_str in history_dict:
			categories.update(cat for cat in history_dict[date_str] if cat != "PSIs Instaladas")
	
	# ====== CRITICAL: SORT CATEGORIES ALPHABETICALLY ====== #
	sorted_categories = sorted(categories)
	# ====================================================== #
	
	# Initialize plot data with None (for gaps)
	plot_data = {cat: [None] * len(date_strings) for cat in sorted_categories}
	
	# Fill available data
	for i, date_str in enumerate(date_strings):
		history_source = history_dict if date_str in history_dict else None
		data_source = data_dict if date_str in data_dict else None

		for cat in sorted_categories:
			if history_source and cat in history_source[date_str]:
				plot_data[cat][i] = sum(history_source[date_str][cat].values())
			elif data_source and cat in data_source[date_str]:
				plot_data[cat][i] = sum(data_source[date_str][cat].values())
	
	# Create plot
	fig = plt.figure(figsize=(10, 6))
	
	# ====== PLOT IN SORTED ORDER ====== #
	for cat in sorted_categories:
		plt.plot(
			selected_dates, 
			plot_data[cat],
			marker='o',
			linewidth=2,
			label=cat
			# NO COLOR SPECIFIED - LET MATPLOTLIB HANDLE IT
		)
	# ================================================ #
	
	# Configure plot
	plt.title("Tendência Obsolescência")
	plt.ylabel("Total")
	plt.grid(True, linestyle='--', alpha=0.7)
	
	# Date formatting
	ax = plt.gca()
	ax.set_xticks(selected_dates)
	ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%y"))
	plt.gcf().autofmt_xdate(rotation=45, ha='center')
	
	# ====== LEGEND AT THE BOTTOM ====== #
	plt.legend(
		loc='upper center',
		bbox_to_anchor=(0.5, -0.15),
		frameon=True,
		ncol=3  # Optional: arrange legend in columns
	)
	# ================================= #
	
	plt.tight_layout(rect=[0, 0, 1, 0.95])
	os.makedirs('output', exist_ok=True)
	fig.savefig('./output/Obsolescência Tendência.png', dpi=300, bbox_inches='tight')
	plt.close(fig)
	
	print("Plot saved to ./output/Obsolescência Tendência.png")
	return fig

def plot_individual_trend(data_dict, output_dir="./output/tendências", num_months=12, color_dict=None):
	"""
	Saves individual line plots for each category (ignoring PSI) as PNG files.
	
	Args:
		data_dict (dict): Nested dictionary with structure {date: {category: {sub_key: value}}}
		output_dir (str): Directory to save PNG files (default: "category_plots")
		num_months (int): Number of recent months to display (default: 12)
		color_dict (dict): Dictionary mapping category names to colors (matplotlib-compatible colors)
	"""
	# Create output directory if it doesn't exist
	os.makedirs(output_dir, exist_ok=True)
	
	# Convert to datetime and sort chronologically
	date_objs = sorted([datetime.strptime(d, "%m/%y") for d in data_dict.keys()])
	
	# Select most recent months
	selected_dates = date_objs[-num_months:] if len(date_objs) > num_months else date_objs
	
	# Prepare categories (excluding PSI)
	categories = set()
	for date_obj in selected_dates:
		date_str = date_obj.strftime("%m/%y")
		for category in data_dict[date_str].keys():
			if category != "PSI":
				categories.add(category)
	
	# Default colors if not provided
	if color_dict is None:
		color_dict = {}
		# Generate distinct colors for each category
		colors = plt.cm.tab10.colors
		for i, category in enumerate(categories):
			color_dict[category] = colors[i % len(colors)]
	
	# Plot each category separately
	for category in categories:
		# Create new figure for each category
		plt.figure(figsize=(10, 6))
		
		# Prepare data for this category
		values = []
		for date_obj in selected_dates:
			date_str = date_obj.strftime("%m/%y")
			if category in data_dict[date_str]:
				values.append(sum(data_dict[date_str][category].values()))
			else:
				values.append(0)
		
		# Get color for this category
		line_color = color_dict[category]
		
		# Plot the line
		plt.plot(selected_dates, values, marker='o', linewidth=2, color=line_color)
		
		# Configure plot appearance
		plt.title(f"{category} Tendência Obsolescência")
		# plt.xlabel("Data")
		plt.ylabel("Total")
		plt.grid(True, linestyle='--', alpha=0.7)
		
		# Format x-axis
		plt.gca().set_xticks(selected_dates)
		plt.gca().xaxis.set_major_formatter(mdates.DateFormatter("%m/%y"))
		plt.gcf().autofmt_xdate(rotation=45, ha='right')
		
		# Remove top/right spines for cleaner look
		plt.gca().spines['top'].set_visible(False)
		plt.gca().spines['right'].set_visible(False)
		
		# Save as PNG
		safe_filename = f"{category.replace('/', '_')}.png"
		output_path = os.path.join(output_dir, safe_filename)
		plt.savefig(output_path, bbox_inches='tight', dpi=300)
		plt.close()  # Close figure to free memory
	
	print(f"Saved {len(categories)} plots to {output_dir}/")

def plot_obsolescence_vs_totals(data_dict, totals_dict):
	"""
	Plots a grouped bar chart comparing obsolescence vs total values for the most recent common date,
	with separate subplots for non-PSI categories and PSI arranged horizontally, independent Y-axis scaling,
	and a non-overlapping unified legend.
	
	Args:
		data_dict (dict): Nested dictionary with structure {date: {category: {sub_key: value}}}
		totals_dict (dict): Dictionary with structure {date: {category: total_value}}
	"""
	# Find common dates between both dictionaries
	common_dates = set(data_dict.keys()) & set(totals_dict.keys())
	
	if not common_dates:
		print("Error: No common dates found between data_dict and totals_dict")
		return
	
	# Convert to datetime and find most recent common date
	recent_date = max(
		common_dates, 
		key=lambda d: datetime.strptime(d, "%m/%y")
	)
	
	# Get data for the most recent common date
	data_categories = data_dict[recent_date]
	total_categories = totals_dict[recent_date]
	
	# Prepare categories: non-PSI and PSI separately
	non_psi_categories = sorted(
		set(data_categories.keys()) & set(total_categories.keys()) - {"PSIs Instaladas"}
	)
	
	# Check if PSI exists in both datasets
	include_psi = "PSIs Instaladas" in data_categories and "PSIs Instaladas" in total_categories
	
	if not non_psi_categories and not include_psi:
		print("Error: No valid categories found")
		return
	
	# Create figure with proportional width allocation
	fig = plt.figure(figsize=(14, 7))
	fig.suptitle(f"Registros de Obsolescência x Todos os Registros ({recent_date})", fontsize=16, y=0.98)
	
	# Create grid layout with proportional widths
	width_ratios = [4, 1] if include_psi else [1, 0]
	gs = GridSpec(1, 2, width_ratios=width_ratios, wspace=0.10)
	
	# Plot non-PSI categories on the left subplot
	ax1 = fig.add_subplot(gs[0])
	ax2 = None
	
	# Variables for unified legend
	legend_handles = []
	
	# Plot non-PSI categories
	if non_psi_categories:
		obsolescence_vals = [sum(data_categories[cat].values()) for cat in non_psi_categories]
		total_vals = [total_categories[cat] for cat in non_psi_categories]
		
		x = np.arange(len(non_psi_categories))
		width = 0.35
		
		# Plot bars and collect handles for legend
		obs_bar = ax1.bar(x - width/2, obsolescence_vals, width, color='#1f77b4')
		tot_bar = ax1.bar(x + width/2, total_vals, width, color='#ff7f0e')
		
		# Store first instance of each bar type for legend
		legend_handles = [obs_bar[0], tot_bar[0]]
		
		# Configure subplot appearance
		# ax1.set_title("Non-PSI Categories", pad=15)
		ax1.set_ylabel("Ocorrências", fontsize=12)
		ax1.set_xticks(x)
		ax1.set_xticklabels(non_psi_categories)
		ax1.grid(axis='y', linestyle='--', alpha=0.7)
		
		# Set y-axis limits based on non-PSI data
		max_val = max(max(obsolescence_vals), max(total_vals)) * 1.15
		ax1.set_ylim(0, max_val)
		
		# Add value labels
		for i, val in enumerate(obsolescence_vals):
			ax1.text(i - width/2, val + max_val*0.01, str(val), 
					 ha='center', va='bottom', fontsize=9)
		
		for i, val in enumerate(total_vals):
			ax1.text(i + width/2, val + max_val*0.01, str(val), 
					 ha='center', va='bottom', fontsize=9)
	
	# Plot PSI category on the right subplot if available
	if include_psi:
		ax2 = fig.add_subplot(gs[1])
		psi_obsolescence = sum(data_categories["PSIs Instaladas"].values())
		psi_total = total_categories["PSIs Instaladas"]
		
		x = np.array([0])  # Single category position
		width = 0.5
		
		# Plot bars
		ax2.bar(x - width/2, psi_obsolescence, width, color='#1f77b4')
		ax2.bar(x + width/2, psi_total, width, color='#ff7f0e')
		
		# Configure subplot appearance
		# ax2.set_title("PSI Category", pad=15)
		# ax2.set_ylabel("Ocorrências", fontsize=12)
		ax2.set_xticks(x)
		ax2.set_xticklabels(["PSIs Instaladas"])
		ax2.grid(axis='y', linestyle='--', alpha=0.7)
		
		# Set independent y-axis limits for PSI
		psi_max_val = max(psi_obsolescence, psi_total) * 1.15
		ax2.set_ylim(0, psi_max_val)
		
		# Add value labels
		ax2.text(-0.25, psi_obsolescence + psi_max_val*0.01, 
				 str(psi_obsolescence), ha='center', va='bottom', fontsize=9)
		ax2.text(0.25, psi_total + psi_max_val*0.01, 
				 str(psi_total), ha='center', va='bottom', fontsize=9)
	
	# Create unified legend at top right with frame and single column
	if legend_handles:
		# Place legend in the top right of the figure
		fig.legend(
			legend_handles,
			['Obsolescência', 'Todos os Registros'],
			loc='upper right',
			bbox_to_anchor=(0.9, 1),
			ncol=1,  # Single column
			frameon=True,  # Add frame
			fancybox=True,  # Rounded corners
			shadow=False,  # Remove shadow for cleaner look
			fontsize=11,
		)
	
	# Adjust layout to prevent overlap
	# plt.tight_layout(rect=[0, 0, 1, 0.92])  # Reserve space at top
	plt.subplots_adjust(top=0.90)  # Additional space for legend
	plt.savefig("./output/Obsolescência x Total.png", bbox_inches='tight', dpi=300)
	plt.close()

	print("Plot saved to ./output/Obsolescência x Total.png")

def plot_psi_data(data_dict, start_date, n_months=None):
	# Parse dates and find min/max dates
	parsed_data = []
	for date_str, value in data_dict.items():
		month, year = map(int, date_str.split('/'))
		dt = datetime(year + 2000, month, 1)  # Convert to datetime
		parsed_data.append((dt, date_str, value))
	
	if not parsed_data:
		print("No data to plot")
		return None

	if n_months:
		# Find min and max dates in the dataset
		min_date = min(dt for dt, _, _ in parsed_data)
		max_date = start_date
		
		# Create complete sequence of months from min_date to max_date
		current = min_date
		complete_sequence = []
		while current <= max_date:
			date_str = f"{current.month:02d}/{current.year % 100:02d}"
			complete_sequence.append((current, date_str))
			current += relativedelta(months=1)
		
		# Create complete dataset with zeros for missing months
		complete_data = {}
		for dt, date_str in complete_sequence:
			complete_data[date_str] = data_dict.get(date_str, 0)
		
		# Re-parse the complete data and sort
		parsed_data = []
		for date_str, value in complete_data.items():
			month, year = map(int, date_str.split('/'))
			dt = datetime(year + 2000, month, 1)
			parsed_data.append((dt, date_str, value))
		parsed_data.sort(key=lambda x: x[0])
	
	# Calculate cumulative sums for the entire history
	cumulative = 0
	bar_values = []
	line_values = []
	labels = []
	dates = []
	
	for dt, date_str, value in parsed_data:
		cumulative += value
		bar_values.append(value)
		line_values.append(cumulative)
		labels.append(date_str)
		dates.append(dt)
	
	# Apply month limit if specified (show most recent n_months)
	if n_months and n_months < len(parsed_data):
		bar_values = bar_values[-n_months:]
		line_values = line_values[-n_months:]
		labels = labels[-n_months:]
		dates = dates[-n_months:]
	
	# Create figure and primary axis for bars
	fig, ax1 = plt.subplots(figsize=(12, 6))
	
	# Plot bar graph
	ax1.bar(labels, bar_values, color='skyblue', alpha=0.7, width=0.6)
	ax1.set_ylabel('Variação mensal', color='tab:blue')
	ax1.tick_params(axis='y', labelcolor='tab:blue')
	ax1.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
	
	# Create secondary axis for line graph
	ax2 = ax1.twinx()
	ax2.plot(labels, line_values, color='tab:red', marker='o', linewidth=2)
	ax2.set_ylabel('Total cumulativo', color='tab:red')
	ax2.tick_params(axis='y', labelcolor='tab:red')
	ax2.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
	
	# Formatting
	plt.title('Obsolescências resolvidas por PSI: Variação Mensal + Cumulativo')
	plt.grid(True, linestyle='--', alpha=0.7)
	plt.gcf().autofmt_xdate(rotation=45, ha='center')  # Auto-rotate dates
	plt.tight_layout()

	# Save graph
	os.makedirs('output', exist_ok=True)
	fig.savefig('./output/Variação Mensal PSI.png', dpi=300, bbox_inches='tight')
	plt.close(fig)

	print("Plot saved to ./output/Variação Mensal PSI.png")
	return fig

if __name__ == "__main__":
	try:
		# Load data from JSON file
		with open('./data_dump/results.json', 'r', encoding='utf-8') as f:
			sample_data = json.load(f)
		print("Data loaded successfully from ./data_dump/results.json")

		with open('./data_dump/totals.json', 'r', encoding='utf-8') as f:
			totals_data = json.load(f)
		print("Data loaded successfully from ./data_dump/totals.json")

		with open('./data_dump/psi_history.json', 'r', encoding='utf-8') as f:
			psi_history_data = json.load(f)
		print("Data loaded successfully from ./data_dump/psi_history.json")

		with open('./data_dump/eto_history.json', 'r', encoding='utf-8') as f:
			eto_history_data = json.load(f)
		print("Data loaded successfully from ./data_dump/eto_history.json")

		with open('./data_dump/eto_answered_history.json', 'r', encoding='utf-8') as f:
			eto_answered_history_data = json.load(f)
		print("Data loaded successfully from ./data_dump/eto_answered_history.json")

		with open('./data_dump/smp_history.json', 'r', encoding='utf-8') as f:
			smp_history_data = json.load(f)
		print("Data loaded successfully from ./data_dump/smp_history.json")

		history_dict = {}
		for date, value in eto_history_data.items():
			if date in history_dict:
				history_dict[date]["ETOs Aprovados"] = {'t': value}
			else:
				history_dict[date] = {"ETOs Aprovados": {'t': value}}

		for date, value in eto_answered_history_data.items():
			if date in history_dict:
				history_dict[date]["ETOs Respondidos"] = {'t': value}
			else:
				history_dict[date] = {"ETOs Respondidos": {'t': value}}

		for date, value in smp_history_data.items():
			if date in history_dict:
				history_dict[date]["SMPs Pendentes"] = {'t': value}
			else:
				history_dict[date] = {"SMPs Pendentes": {'t': value}}

		# Set label maps
		labels_graph = {
			"1": "PUV", "2": "Alto Crít.", "3": "Baixo Crít.",
			"4": "Não Crít.", "5": "Livre Man.", "6": "N/A",
			"NA": "Diversos"
		}
		
		labels_legend = {
			"1": "1: PUV - Ponto Único de Vulnerabilidade", "2": "2: Alto Crítico", "3": "3: Baixo Crítico",
			"4": "4: Não Crítico", "5": "5: Livre de Manutenção", "6": "6: N/A",
			"NA": "Diversos"
		}
		
		# Set pie colors
		# Example with custom color mapping:
		# 1   Muted Deep Rose  #A94442 Serious but less aggressive than red
		# 2   Dusty Terracotta #C78D7E Subdued urgency, warm
		# 3   Warm Taupe       #D4B483 Balanced, neutral, soft alert
		# 4   Pale Sand        #E8D8B9 Gentle, transitional
		# 5   Cool Mist Green  #C8D8C0 Calm and grounded
		# 6   Soft Gray-Blue   #B0C4D6 Cool and tranquil, least critical
		custom_colors_A = {"1": "#A94442", "2": "#C78D7E", "3": "#D4B483",
						 "4": "#E8D8B9", "5": "#C8D8C0", "6": "#B0C4D6",
						 "NA": "#CCCCCC" }

		# 1   Deep Claret     #7B2E2E Serious, rich, subtly commanding
		# 2   Burnt Sienna    #A65E4E Warm, earthy tension
		# 3   Dark Chestnut   #B89464 Balanced with a vintage, muted presence
		# 4   Smoky Beige     #CBB98E Soft but grounded transitional tone
		# 5   Dull Sage       #9BB491 Still calm but with added earthiness
		# 6   Steel Dust Blue #7D9FB2 Understated and serene, fades into background
		custom_colors_B = {"1": "#7B2E2E", "2": "#A65E4E", "3": "#B89464",
						 "4": "#CBB98E", "5": "#9BB491", "6": "#7D9FB2",
						 "NA": "#CCCCCC" }

		# 1   Dusty Rose      #B85654 Keeps seriousness, now more alive
		# 2   Coral Clay      #D29486 Toasty, approachable
		# 3   Golden Wheat    #E2C290 Balanced warmth
		# 4   Pale Apricot    #F1E2C2 Creamy and welcoming
		# 5   Fresh Aloe      #CFE7C9 Inviting, calm and fresh
		# 6   Powder Blue Fog #BFD4E4 Airy and serene
		custom_colors_A2 = {"1": "#B85654", "2": "#D29486", "3": "#E2C290",
						 "4": "#F1E2C2", "5": "#CFE7C9", "6": "#BFD4E4",
						 "NA": "#CCCCCC" }

		# 1   Bordeaux Blush #8F3C3C Still grounded, more expressive
		# 2   Spiced Clay    #BB7260 Warm and gently commanding
		# 3   Honeyed Umber  #CBA167 Muted richness with clarity
		# 4   Sandy Oatmilk  #D9C896 Refined softness, now lighter
		# 5   Sage Tea       #A9C0A0 Harmonious green with new lift
		# 6   Slate Sky      #90AEC0 Cool, calm, more visible
		custom_colors_B2 = {"1": "#8F3C3C", "2": "#BB7260", "3": "#CBA167",
						 "4": "#D9C896", "5": "#A9C0A0", "6": "#90AEC0",
						 "NA": "#CCCCCC" }

		# Set pie OBS comments
		obs = [
			"\n    Todos os gráficos referem-se apenas à obsolescência",
			"\n    ETOs: Aprovados",
			"    SMTs: Pendentes de encerramento",
			"    MPs: Ativas",
			"    PSIs: Instaladas",
			"    SMPs: Pendentes",
			f"\n    Data: {(datetime.now() + relativedelta(months=-1)).strftime("%m/%y")}"
		]

		# # Plot pies
		# generate_combined_pie_chart_with_obs(data_dict=sample_data, color_map=custom_colors_B2, labels_graph=labels_graph, labels_legend=labels_legend, obs_text=obs, obs_title="OBS")
		generate_individual_pie_charts(data_dict=sample_data, color_map=custom_colors_B2, figsize=(6, 6), two_pointer=False, labels_graph=labels_graph, labels_legend=labels_legend)
		
		# Plot trends
		plot_trend(data_dict=sample_data, num_months=12, history_dict=history_dict)
		# plot_individual_trend(data_dict=sample_data, num_months=12)

		# Plot bar comparison obsolescence against total
		plot_obsolescence_vs_totals(data_dict=sample_data, totals_dict=totals_data)

		# Plot PSI trend and monthly increase
		plot_psi_data(data_dict=psi_history_data, start_date=datetime.now() + relativedelta(months=-1), n_months=12)

	except FileNotFoundError:
		print("File ./data_dump/results.json not found.")
	except json.JSONDecodeError as e:
		print(f"Error decoding JSON: {e}")
