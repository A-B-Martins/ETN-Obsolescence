#!/usr/bin/env python3

import re, json, pyodbc, shutil
from pathlib import Path
from datetime import datetime
from dateutil.relativedelta import relativedelta

from scripts.utils import *
from scripts.maximo_querier import *
from scripts.formatted_logger import LoggingLevel, get_logger

logger = get_logger(LoggingLevel.DEBUG, "py.run")
color_important = "\x1b[38;5;10m"

def print_results(views, index:int=0):
	for key in views.keys():
		if views[key] is not None:
			print(f"{key}: len {views[key].len}")
			print(views[key].row(index))
			print()

def get_query_parameters(cursor, query_name):
	try:
		# Get parameter details
		params = []
		columns = cursor.procedureColumns(procedure=query_name)
		
		for col in columns:
			if col.column_type in (pyodbc.SQL_PARAM_INPUT, pyodbc.SQL_PARAM_INPUT_OUTPUT):
				params.append({
					'name': col.column_name,
					'type': col.type_name,
					'data_type': col.data_type,
					'nullable': col.nullable
				})
		return params
	except pyodbc.Error:
		return None  # Function not supported by driver

def print_params(table, params):
	if params:
		logger.debug(f"Parameters needed for {table}:")
		for p in params:
			logger.debug(f"- {p['name']} ({p['type']})")
	else:
		logger.debug("Could not retrieve parameters - try alternative methods")

"""
ETO
	view ETO_CONS_GER
		STATUS: APROVADO
SMT
	view? SMT_CONS_GERAL
PSI
	view PSI_CONS_GERAL
		Data de encerramento: "DTPROCCON"

	view PSI_CONS_REGISTRO(?)
		db.cursor.execute("{CALL PSI_CONS_REGISTRO(?)}", ("0001.06",))
			ITEMOBSNAO
			ITEMOBSSIM
SMP
	table SMP_GERAL
		PRIORIDADE: "II-H" or "6"

	SMP_CONS_REGISTRO(?)
		DESCRICAO:
			match keywords "obsolescência", "obsoleto", "descontinuado(s) pelo fabricante", "descontinuado", "não foi encontrado item substituto"
MP
	MODPROJ_CONSGERAL ?
"""

obso_regexes = [
	# obsolescência, obsoleto.
	r"(?i)[o]+\s*[b]+\s*[s]+\s*[o]+\s*[l]+\s*[e]+\s*(?:(?:[s]+\s*[c]+\s*[êeéè]+\s*[n]+\s*[c]+\s*[i]+\s*[a]+\s*)|(?:[t]+\s*[o]+))",
	# descontinuado(s) pelo fabricante
	r"(?i)[d]+\s*[e]+\s*[s]+\s*[c]+\s*[o]+\s*[n]+\s*[t]+\s*[i]+\s*[n]+\s*[u]+\s*[a]+\s*[d]+\s*[o]+\s*[s]*\s*[p]+\s*[e]+\s*[l]+\s*[oa]+\s*[f]+\s*[a]+\s*[b]+\s*[r]+\s*[i]+\s*[c]+\s*[a]+\s*[n]+\s*[t]+\s*[e]+\s*",
	# não (foi) encontrado (item) substituto
	r"(?i)[n]+\s*[ãaâáà]+\s*[o]+\s*(?:(?:[f]+\s*[o]+\s*[i]+\s*)|(?:[f]+\s*[o]+\s*[r]+\s*[a]+\s*[m]+\s*))?[e]+\s*[n]+\s*[c]+\s*[o]+\s*[n]+\s*[t]+\s*[r]+\s*[a]+\s*[d]+\s*[o]+\s*[s]*\s*(?:[i]+\s*[t]+\s*[e]+\s*[m]+\s*[s]*\s*)?[s]+\s*[u]+\s*[b]+\s*[s]+\s*[t]+\s*[i]+\s*[t]+\s*[u]+\s*[t]+\s*[o]+\s*[s]*",
]

def run(db):
	### Fetch data ###
	logger.info("Obtendo ETOs")
	eto = db.get_table("ETO_CONS_GER")
	
	logger.info("Obtendo PSIs")
	psi = db.get_table("PSI_CONS_GERAL")
	psi_extra_columns = {'ITEMOBSSIM': []}
	psi_total = 0
	for psi_i in psi.row():
		try:
			psi_reg = db.call_view("PSI_CONS_REGISTRO", [str(psi_i['SEQNUM']).strip()]).row()[0]
			psi_extra_columns["ITEMOBSSIM"].append(psi_reg["ITEMOBSSIM"])
		except ValueError as e:
			logger.error(f"Unable to find PSI {psi_i["SEQNUM"]} through PSI_CONS_REGISTRO. {e}.")
			psi_extra_columns["ITEMOBSSIM"].append(None)
		except pyodbc.Error as e:
			logger.error(f"{psi_i["SEQNUM"]}: {e}")

	for key, value in psi_extra_columns.items():
		psi.add_column(key, value)
	
	logger.info("Obtendo SMPs")
	smp = db.get_table("SMP_GERAL")
	
	logger.info("Obtendo MPs")
	mp = read_excel(file="./input/PMs.xls", headers=["N ORIGEM", "FASE"], usecols="H, Q")
	mp_2 = read_excel("./input/CIMP & tech.xlsx", headers=["MP", "OBSO", "SYS"], usecols="A, B, C")

	logger.info("Obtendo SMTs")
	smt = read_excel("./input/1. SMT PENDENTE DE ENCERRAMENTO.xlsx", headers=["SMT", "SYS", "OBSO"], usecols="B, D, N")
	smt_db = db.get_table("SMT_CONS_GERAL")
	logger.info("")

	with MaximoQuerier(query_from_history=False, endpoint=1) as mx_db:
		crit_checker = Classcrit(mx_db)

		### MP analysis ###
		logger.info(f"=== Análise MPs ===")
		mp_count = 0
		mp_priority_count = {}
		mp_none_count = 0
		mp_smp_list = []

		mp_smp_closed_count = 0 # MPs ativas com origem em SMP encerrada
		mp_smp_closed_obso_count = 0 # MPs ativas de obsolescência com origem em SMP encerrada
		mp_tech_open_total_count = 0 # MPs ativas de melhoria técnica e CIMP
		mp_smp_closed_obso_list = []
		mp_smp_closed_no_priority_class = [] # SMP with blank PRIORIDADE field
		mp_smp_not_found = []
		mp_smp_closed_obso_no_priority_class_list = []
		mp_smp_needs_manual_check = {"vários": [], "ERROR!": []}

		# Loop MPs from spreadsheet
		for mp_2_i in mp_2.row():
			mp_tech_open_total_count += 1
			if str(mp_2_i['OBSO']).strip().upper() in ["SIM"]:
				classcrit = crit_checker.check_classcrit(mp_2_i, "SYS")
				if classcrit in mp_priority_count: mp_priority_count[classcrit] += 1
				else: mp_priority_count[classcrit] = 1

		logger.info(f"MPs ativas de MELHORIA TÉCNICA e CIMP: {mp_tech_open_total_count}")
		logger.info(f"{color_important}MPs Ativas de OBSOLESCÊNCIA com origem em MELHORIA TÉCNICA e CIMP: {sum(mp_priority_count.values())}")

		# Loop MPs with SMP origin
		for mp_i in mp.row():
			# Select only active ones
			if str(mp_i['FASE']).strip() not in ['0/ CANCELADO', '0/ ENCERRADO']:
				mp_count += 1
				mp_smp = str(mp_i['N ORIGEM']).strip()
				
				# Check if smp number is blank
				if mp_smp in ["", "None"]:
					mp_none_count += 1
					logger.warning(f"None: {mp_i['N ORIGEM']}")
				else:
					delta = 6 - len(mp_smp)
					mp_smp = "0"*delta + mp_smp
					mp_smp = mp_smp[:4] + "." + mp_smp[4:]
					mp_smp_list.append(mp_smp)

				found = False
				for smp_i in smp.row():
					# Find smp in smp table
					if mp_smp == str(smp_i["SEQSMP"]).strip():
						# Check if it's CANCELADO or ENCERRADO
						if str(smp_i["STATUS"]).strip() in ["CANCELADO", "ENCERRADO"]:
							mp_smp_closed_count += 1
							
							# Check if priority is not empty and is II-H or 6
							if smp_i["PRIORIDADE"] is not None:
								if str(smp_i["PRIORIDADE"]).strip() in ["II-H", "II - H", "II- H", "II -H", "6"]:
									# smp is CANCELADO and OBSOLESCENCE priority
									mp_smp_closed_obso_count += 1
									mp_smp_closed_obso_list.append(smp_i)
									classcrit = crit_checker.check_classcrit(smp_i)
									if classcrit in mp_priority_count: mp_priority_count[classcrit] += 1
									else: mp_priority_count[classcrit] = 1
									if classcrit in mp_smp_needs_manual_check: mp_smp_needs_manual_check[classcrit].append(smp_i)
							else:
								# SMP has no priority class, save at list
								mp_smp_closed_no_priority_class.append(smp_i)
								
								# check SMP descrição field for mentions about obsolescence
								try:
									smp_reg = db.call_view("SMP_CONS_REGISTRO", [str(smp_i['SEQSMP']).strip()]).row()[0]
									for pattern in obso_regexes:
										# if mention found, count and save at list.
										if re.findall(pattern, smp_reg["DESCRICAO"]):
											mp_smp_closed_obso_count += 1
											mp_smp_closed_obso_no_priority_class_list.append(smp_i)
											classcrit = crit_checker.check_classcrit(smp_i)
											if classcrit in mp_priority_count: mp_priority_count[classcrit] += 1
											else: mp_priority_count[classcrit] = 1
											if classcrit in mp_smp_needs_manual_check: mp_smp_needs_manual_check[classcrit].append(smp_i)
								except pyodbc.Error as e:
									logger.error(f"{smp_i["SEQSMP"]}: {e}")
						
						found = True
						break
				
				if not found:
					# Save SMP not found on smp list
					mp_smp_not_found.append(mp_smp)

		# logger.info(f"MPs ATIVAS com origem em SMP: {mp_count}")
		logger.info(f"MPs ATIVAS com origem em SMP ENCERRADA: {mp_smp_closed_count}")
		
		# logger.info(f"MPs ATIVAS com origem em SMP ENCERRADA e PRIORIDADE em BRANCO: {len(mp_smp_closed_no_priority_class)}")
		# if len(mp_smp_closed_no_priority_class) > 0:
		# 	logger.warning(f"\tSMPs: {[smp["SEQSMP"] for smp in mp_smp_closed_no_priority_class]}")
		
		# logger.info(f"MPs ATIVAS com origem em SMP ENCERRADA e PRIORIDADE em BRANCO analisadas como OBSOLESCÊNCIA: {len(mp_smp_closed_obso_no_priority_class_list)}")
		# if len(mp_smp_closed_obso_no_priority_class_list) > 0:
		# 	logger.warning(f"\tSMPs: {[smp["SEQSMP"] for smp in mp_smp_closed_obso_no_priority_class_list]}")
		
		logger.info(f"{color_important}Total de MPs ATIVAS com origem em SMP ENCERRADA e PRIORIDADE OBSOLESCÊNCIA: {mp_smp_closed_obso_count}\nCriticidades: {mp_priority_count}")

		### SMP analysis ###
		logger.info(f"\n=== Análise SMPs ===")
		smp_active_count = 0 # SMPs ativas
		smp_priority_count = {}
		smp_active_obso_count = 0 # SMPs ativas de obsolescência
		smp_active_obso_list = []
		smp_active_no_priority_class = []
		smp_active_obso_no_priority_class_list = []
		smp_needs_manual_check = {"vários": [], "ERROR!": []}
		smp_history = {}

		for smp_i in smp.row():
			if str(smp_i["STATUS"]).strip() not in ["CANCELADO", "ENCERRADO"]:
				smp_active_count += 1
				
			# 	if smp_i["PRIORIDADE"] is not None:
			# 		if str(smp_i["PRIORIDADE"]).strip() in ["II-H", "II - H", "II- H", "II -H", "6"]:
			# 			smp_active_obso_count += 1
			# 			smp_active_obso_list.append(smp_i)
			# 			classcrit = crit_checker.check_classcrit(smp_i)
			# 			if classcrit in smp_priority_count: smp_priority_count[classcrit] += 1
			# 			else: smp_priority_count[classcrit] = 1
			# 			if classcrit in smp_needs_manual_check: smp_needs_manual_check[classcrit].append(smp_i)
			# 	else:
			# 		smp_active_no_priority_class.append(smp_i)
								
			# 		# check SMP descrição field for mentions about obsolescence
			# 		try:
			# 			smp_reg = db.call_view("SMP_CONS_REGISTRO", [str(smp_i['SEQSMP']).strip()]).row()[0]
			# 			for pattern in obso_regexes:
			# 				# if mention found, count and save at list.
			# 				if re.findall(pattern, smp_reg["DESCRICAO"]):
			# 					smp_active_obso_count += 1
			# 					smp_active_obso_no_priority_class_list.append(smp_i)
			# 					classcrit = crit_checker.check_classcrit(smp_i)
			# 					if classcrit in smp_priority_count: smp_priority_count[classcrit] += 1
			# 					else: smp_priority_count[classcrit] = 1
			# 					if classcrit in smp_needs_manual_check: smp_needs_manual_check[classcrit].append(smp_i)
			# 		except pyodbc.Error as e:
			# 			logger.error(f"{smp_i["SEQSMP"]}: {e}")
			
			if (status:=str(smp_i["STATUS"]).strip()) not in ["CANCELADO"]:
				smp_i_obsolescence = False
				if smp_i["PRIORIDADE"] is None:
					try:
						smp_reg = db.call_view("SMP_CONS_REGISTRO", [str(smp_i['SEQSMP']).strip()]).row()[0]
						for pattern in obso_regexes:
							if re.findall(pattern, smp_reg["DESCRICAO"]):
								smp_i_obsolescence = True
					except pyodbc.Error as e:
						logger.error(f"{smp_i["SEQSMP"]}: {e}")
						pass

				if smp_i["PRIORIDADE"] is not None or smp_i_obsolescence:
					if (str(smp_i["PRIORIDADE"]).strip() in ["II-H", "II - H", "II- H", "II -H", "6"]) and type(smp_i['APARTEC']) == datetime:
						now = datetime.now()
						smp_closure = smp_i['DTENCERR'] if smp_i['DTENCERR'] else now
						months = get_month_year_list(smp_i['APARTEC'], smp_closure)
						
						for month in months:
							if month in smp_history:
								smp_history[month] += 1
							else:
								smp_history[month] = 1

						if (now + relativedelta(months=-1)).strftime("%m/%y") in months:
							smp_active_obso_count += 1
							smp_active_obso_list.append(smp_i)
							classcrit = crit_checker.check_classcrit(smp_i)
							
							if classcrit in smp_priority_count: smp_priority_count[classcrit] += 1
							else: smp_priority_count[classcrit] = 1
							
							if classcrit in smp_needs_manual_check: smp_needs_manual_check[classcrit].append(smp_i)

		logger.info(f"SMPs ATIVAS: {smp_active_count}")
		
		# logger.info(f"SMPs ATIVAS com PRIORIDADE em branco: {len(smp_active_no_priority_class)}")
		# if len(smp_active_no_priority_class) > 0:
		# 	logger.warning(f"\tSMPs: {[smp["SEQSMP"] for smp in smp_active_no_priority_class]}")

		# logger.info(f"SMPs ATIVAS com PRIORIDADE em branco analisadas como OBSOLESCÊNCIA: {len(smp_active_obso_no_priority_class_list)}")
		# if len(smp_active_obso_no_priority_class_list) > 0:
		# 	logger.warning(f"\tSMPs: {[smp["SEQSMP"] for smp in smp_active_obso_no_priority_class_list]}")
		
		logger.info(f"{color_important}Total de SMPs ATIVAS com PRIORIDADE OBSOLESCÊNCIA: {smp_active_obso_count}\nCriticidades: {smp_priority_count}")

		### PSI analysis ###
		logger.info(f"\n=== Análise PSIs ===")
		psi_closed_count = 0 # PSIs fechadas
		psi_closed_obso_count = 0 # PSIs fechadas de obsolescência
		psi_priority_count = {}
		psi_needs_manual_check = {"vários": [], "ERROR!": []}
		psi_history = {}
		psi_history_seqnum = {}

		for psi_i in psi.row():
			if str(psi_i['STATUS']).strip() in ["ENCERRADO", "ENCERRAMENTO"]:
				psi_closed_count += 1

				if psi_i["ITEMOBSSIM"]:
					psi_closed_obso_count += 1
					classcrit = crit_checker.check_classcrit(psi_i, 'ITEMKKS')
					if classcrit in psi_priority_count: psi_priority_count[classcrit] += 1
					else: psi_priority_count[classcrit] = 1
					
					if classcrit in psi_needs_manual_check: psi_needs_manual_check[classcrit].append(psi_i)

					# TODO: use 'DTLT' instead of DTPROCCON? check if DTLT is datetime object since it can be null/blank
					if type(psi_i["DTLT"]) == datetime and (stamp:=psi_i["DTLT"].strftime("%m/%y")) in psi_history:
						psi_history[stamp] += 1
					else:
						psi_history[stamp] = 1

					if type(psi_i["DTLT"]) == datetime and (stamp:=psi_i["DTLT"].strftime("%m/%y")) in psi_history_seqnum:
						psi_history_seqnum[stamp].append(psi_i["SEQNUM"])
					else:
						psi_history_seqnum[stamp] = [psi_i["SEQNUM"]]

		logger.info(f"PSIs ENCERRADOS: {psi_closed_count}")
		logger.info(f"{color_important}Total de PSIs ENCERRADOS com OBSOLESCÊNCIA: {psi_closed_obso_count}\nCriticidades: {psi_priority_count}")

		### ETO Analysis ###
		logger.info(f"\n=== Análise ETOs ===")
		eto_approved_count = 0 # ETOs aprovados
		eto_approved_obso = 0 # ETOs aprovados de Obsolescência
		eto_answered_count = 0
		eto_answered_obso = 0
		eto_priority_count = {}
		eto_answered_priority_count = {}
		eto_needs_manual_check = {"vários": [], "ERROR!": []}
		eto_history = {}
		eto_answered_history = {}

		for eto_i in eto.row():
			eto_i_status = str(eto_i["STATUS"]).strip()

			if eto_i_status in ["APROVADO"]:
				eto_approved_count += 1
			
			if eto_i_status in ["RESPONDIDO", "RESPOSTA EM APROVAÇÃO"]:
				eto_answered_count += 1

			if eto_i_status in ["APROVADO", "ENCERRADO", "RESPONDIDO", "RESPOSTA EM APROVAÇÃO"] and "Obsolescência" in str(eto_i["RELACAO1"]).strip() and type(eto_i["EMISSAO"]) == datetime:
				now = datetime.now()
				eto_i_closure = eto_i["DTENC"] if eto_i['DTENC'] else now
				months = get_month_year_list(eto_i["EMISSAO"], eto_i_closure)

				for month in months:
					if eto_i_status in ["APROVADO", "ENCERRADO"]:
						if month in eto_history:
							eto_history[month] += 1
						else:
							eto_history[month] = 1
					
					else:
						if month in eto_answered_history:
							eto_answered_history[month] += 1
						else:
							eto_answered_history[month] = 1

				if (now + relativedelta(months=-1)).strftime("%m/%y") in months:

					classcrit = crit_checker.check_classcrit(eto_i)

					if eto_i_status in ["APROVADO", "ENCERRADO"]:
						eto_approved_obso += 1
						
						if classcrit in eto_priority_count: eto_priority_count[classcrit] += 1
						else: eto_priority_count[classcrit] = 1
					else:
						eto_answered_obso += 1

						if classcrit in eto_answered_priority_count: eto_answered_priority_count[classcrit] += 1
						else: eto_answered_priority_count[classcrit] = 1
					
					if classcrit in eto_needs_manual_check: eto_needs_manual_check[classcrit].append(eto_i)

		logger.info(f"ETOs aprovados: {eto_approved_count}")
		logger.info(f"ETOs respondidos: {eto_answered_count}")
		logger.info(f"{color_important}Total de ETOs aprovados com OBSOLESCÊNCIA: {eto_approved_obso}\nCriticidades: {eto_priority_count}")
		logger.info(f"{color_important}Total de ETOs respondidos com OBSOLESCÊNCIA: {eto_answered_obso}\nCriticidades: {eto_answered_priority_count}")

		### SMT Analysis ###
		logger.info(f"\n=== Análise SMTs ===")
		smt_obsol = 0 # SMTs de osbolescência pendentes de encerramento
		smt_pending_closure_count = 0 # SMTs pendentes de encerramento
		smt_priority_count = {}

		# Loop SMTs from spreadsheet
		for smt_i in smt.row():
			if str(smt_i['OBSO']).strip().upper() in ["SIM"]:
				classcrit = crit_checker.check_classcrit(smt_i, "SYS")
				if classcrit in smt_priority_count: smt_priority_count[classcrit] += 1
				else: smt_priority_count[classcrit] = 1

		for smt_i in smt_db.row():
			if smt_i["FASE"] in ["ENCERRAMENTO"] and smt_i["STATUS"] in ["PENDENTE"]:
				smt_pending_closure_count += 1

		logger.info(f"{color_important}SMTs pendente de encerramento (total): {smt_pending_closure_count}")
		logger.info(f"{color_important}SMTs pendente de encerramento (obsolescência): {sum(smt_priority_count.values())}")
		logger.info(f"{color_important}{smt_priority_count}")

		crit_checker.close()

	### Dump data ###
	logger.info(f"\n=== Encerramento ===")
	try:
		now = datetime.now()
		timestamp = now.strftime("%d-%m-%y %H-%M-%S") + f"-{now.microsecond // 1000:03d}"

		# Save results
		try:
			shutil.copyfile(f"{Path(__file__).resolve().parent}/data_dump/results.json", f"{Path(__file__).resolve().parent}/data_dump/results.backup{timestamp}.json")
			
			with open(f"{Path(__file__).resolve().parent}/data_dump/results.json", 'r', encoding="utf-8") as file:
				history_data = json.load(file)
		except FileNotFoundError:
			history_data = {}
		finally:
			# history_data[get_month_year_string(offset=-1)] = {
			# 	"ETO": eto_priority_count,
			# 	"SMT": smt_priority_count,
			# 	"PSI": psi_priority_count,
			# 	"SMP": smp_priority_count,
			# 	"MP": mp_priority_count
			# }

			history_data[get_month_year_string(offset=-1)] = {
				"ETOs Aprovados": eto_priority_count,
				"ETOs Respondidos": eto_answered_priority_count,
				"SMTs Pend. Encer.": smt_priority_count,
				"PSIs Instaladas": psi_priority_count,
				"SMPs Pendentes": smp_priority_count,
				"MPs Ativas": mp_priority_count
			}

		with open(f"{Path(__file__).resolve().parent}/data_dump/results.json", 'w', encoding="utf-8") as file:
			json.dump(history_data, file, indent="\t", ensure_ascii=False)
			print("Data updated successfully at ./data_dump/results.json")

		# Save totals
		try:
			shutil.copyfile(f"{Path(__file__).resolve().parent}/data_dump/totals.json", f"{Path(__file__).resolve().parent}/data_dump/totals.backup{timestamp}.json")
			
			with open(f'{Path(__file__).resolve().parent}/data_dump/totals.json', 'r', encoding='utf-8') as file:
				history_data = json.load(file)
		except FileNotFoundError:
			history_data = {}
		finally:
			history_data[get_month_year_string(offset=-1)] = {
				"ETOs Aprovados": eto_approved_count,
				"ETOs Respondidos": eto_answered_count,
				"SMTs Pend. Encer.": smt_pending_closure_count,
				"PSIs Instaladas": psi_closed_count,
				"SMPs Pendentes": smp_active_count,
				"MPs Ativas": mp_smp_closed_count + mp_tech_open_total_count
			}

		with open(f'{Path(__file__).resolve().parent}/data_dump/totals.json', 'w', encoding='utf-8') as file:
			json.dump(history_data, file, indent="\t", ensure_ascii=False)
			print("Data updated successfully at ./data_dump/totals.json")

		# Save psi_history
		try:
			shutil.copyfile(f"{Path(__file__).resolve().parent}/data_dump/psi_history.json", f"{Path(__file__).resolve().parent}/data_dump/psi_history.backup{timestamp}.json")
		except FileNotFoundError:
			pass

		with open(f'{Path(__file__).resolve().parent}/data_dump/psi_history.json', 'w', encoding='utf-8') as file:
			json.dump(psi_history, file, indent="\t", ensure_ascii=False)
			print("Data updated successfully at ./data_dump/psi_history.json")

		# Save psi_history_seqnum
		try:
			shutil.copyfile(f"{Path(__file__).resolve().parent}/data_dump/psi_history_seqnum.json", f"{Path(__file__).resolve().parent}/data_dump/psi_history_seqnum.backup{timestamp}.json")
		except FileNotFoundError:
			pass

		with open(f'{Path(__file__).resolve().parent}/data_dump/psi_history_seqnum.json', 'w', encoding='utf-8') as file:
			json.dump(psi_history_seqnum, file, indent="\t", ensure_ascii=False)
			print("Data updated successfully at ./data_dump/psi_history_seqnum.json")

		# Save smp_history
		try:
			shutil.copyfile(f"{Path(__file__).resolve().parent}/data_dump/smp_history.json", f"{Path(__file__).resolve().parent}/data_dump/smp_history.backup{timestamp}.json")
		except FileNotFoundError:
			pass

		with open(f'{Path(__file__).resolve().parent}/data_dump/smp_history.json', 'w', encoding='utf-8') as file:
			json.dump(smp_history, file, indent="\t", ensure_ascii=False)
			print("Data updated successfully at ./data_dump/smp_history.json")

		# Save eto_history
		try:
			shutil.copyfile(f"{Path(__file__).resolve().parent}/data_dump/eto_history.json", f"{Path(__file__).resolve().parent}/data_dump/eto_history.backup{timestamp}.json")
		except FileNotFoundError:
			pass

		with open(f'{Path(__file__).resolve().parent}/data_dump/eto_history.json', 'w', encoding='utf-8') as file:
			json.dump(eto_history, file, indent="\t", ensure_ascii=False)
			print("Data updated successfully at ./data_dump/eto_history.json")

		try:
			shutil.copyfile(f"{Path(__file__).resolve().parent}/data_dump/eto_answered_history.json", f"{Path(__file__).resolve().parent}/data_dump/eto_answered_history.backup{timestamp}.json")
		except FileNotFoundError:
			pass

		with open(f'{Path(__file__).resolve().parent}/data_dump/eto_answered_history.json', 'w', encoding='utf-8') as file:
			json.dump(eto_answered_history, file, indent="\t", ensure_ascii=False)
			print("Data updated successfully at ./data_dump/eto_answered_history.json")

	except FileNotFoundError:
		print("File ./data_dump/results.json not found.")
	except json.JSONDecodeError as e:
		print(f"Error decoding JSON: {e}")

	### print items that need manual check ###
	manual_ver_msg = []
	for d, group, d_key in [(eto_needs_manual_check, "ETOs", "ETO"), (psi_needs_manual_check, "PSIs", "SEQNUM"), (smp_needs_manual_check, "SMPs", "SEQSMP"), (mp_smp_needs_manual_check, "MP's SMPs", "SEQSMP")]:
		nl = False
		
		for key in d.keys():
			if d[key]:
				# logger.info(f"{color_important}{group} {key}: {[item[d_key] for item in d[key]]}")
				manual_ver_msg.append(f"{color_important}{group} {key}: {[item[d_key] for item in d[key]]}")
				nl = True

		# if nl: logger.info("")
		if nl: manual_ver_msg.append("")

	if manual_ver_msg:
		logger.info("\n=== Verificação manual necessária ===")
		for msg in manual_ver_msg:
			logger.info(msg)

if __name__=="__main__":
	with MDE() as db:
		run(db)

	# _views=db.list_views(False)
	# tables=db.list_tables(False)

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


	# db.cursor.execute("{CALL PSI_CONS_REGISTRO(?)}", ("0001.06",))

	# column_names = [column[0] for column in db.cursor.description]
	# print("Column names:", column_names)

	# results = db.cursor.fetchall()

	# for row in results:
	# 	for i, value in enumerate(row):
	# 		print(f"{column_names[i]}: {value}")
	# 	print("---")
