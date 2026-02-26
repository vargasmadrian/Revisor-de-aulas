import csv
import os
import pandas as pd
from openai import OpenAI

# Initialize client here if key exists
client = None
if os.environ.get("OPENAI_API_KEY"):
    client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

def generate_observation(cre, rub, minuc, cal, ret):
    # Generar con IA
    if not client:
        # Fallback sin IA en caso de no tener API Key configurado
        total = cre + rub + minuc + cal + ret
        if total >= 18:
            return "Excelente labor integral, cumple con todos los parámetros de evaluación."
        elif total >= 12:
            return "Buen trabajo, pero puede mejorar varios detalles en su evaluación."
        else:
            return "Evaluación deficiente, requiere revisión urgente de sus estrategias académicas."

    prompt = f"El docente obtuvo los siguientes puntajes (1-4, 4 es excelente, 1 es nulo): Creatividad: {cre}, Rúbrica: {rub}, Minuciosidad: {minuc}, Calificaciones: {cal}, Retroalimentación: {ret}. Genera una observación en máximo 10 palabras indicando qué hizo bien o qué le faltó."
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Eres un evaluador académico. Responde siempre en máximo 10 palabras, directo y constructivo. No ofendas."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=30,
            temperature=0.7
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"Error IA: {e}")
        return "Fallo general en validación de proceso autoevaluativo."

def clean_score(val):
    try:
        score = int(float(val))
        return score if score > 0 else 1
    except:
        return 1

def load_data(filename, key_col='NRC'):
    data = {}
    if os.path.exists(filename):
        with open(filename, mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                nrc = row.get(key_col, '').strip()
                if nrc:
                    data[nrc] = row
    return data

def load_revision_data(filename):
    data = {}
    if os.path.exists(filename):
        try:
            df = pd.read_excel(filename, header=None)
            df_data = df.iloc[5:].dropna(subset=[6])
            for _, row in df_data.iterrows():
                try:
                    nrc = str(int(row[6])).strip()
                    cre = clean_score(row[7])
                    minu = clean_score(row[9])
                    data[nrc] = {"CREATIVIDAD": cre, "MINUCIOSIDAD": minu}
                except Exception as e:
                    pass
        except Exception as e:
            print(f"Error leyendo {filename}: {e}")
    else:
        print(f"Archivo no encontrado: {filename}")
    return data

def main():
    base_dir = ".." 
    aulas_file = os.path.join(base_dir, 'aulas.csv')
    rubricas_file = os.path.join(base_dir, 'aulas_con_rubricas.csv')
    repotenciada_file = os.path.join(base_dir, 'aulas_con_rubrica_repotenciada.csv')
    retro_file = os.path.join(base_dir, 'aulas_retroalimentacion.csv')
    revision_file = os.path.join(base_dir, 'Revision.xlsx')
    
    out_file = 'aulas_integradas.csv'

    print("Cargando aulas bases...")
    aulas_base = []
    if not os.path.exists(aulas_file):
        print(f"No se encontró el archivo base {aulas_file}")
        return
        
    with open(aulas_file, mode='r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        for row in reader:
            aulas_base.append(row)

    print("Cargando datos adicionales...")
    dict_rubricas = load_data(rubricas_file)
    dict_repotenciada = load_data(repotenciada_file)
    dict_retro = load_data(retro_file)
    dict_revision = load_revision_data(revision_file)

    # Preparar campos nuevos (manteniendo los base primero)
    out_fields = fieldnames.copy()
    new_cols = ['CREATIVIDAD', 'RUBRICA', 'MINUCIOSIDAD', 'CALIFICACIONES', 'RETROALIMENTACION', 'TOTAL', 'OBSERVACIONES']
    for col in new_cols:
        if col not in out_fields:
            out_fields.append(col)

    # Integrar y escribir
    print(f"Iniciando integración en {out_file}...")
    with open(out_file, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=out_fields)
        writer.writeheader()
        
        for i, base_row in enumerate(aulas_base):
            nrc = base_row.get('NRC', '').strip()
            
            # Fetch from Normal
            norm_rub = dict_rubricas.get(nrc, {}).get('ESTADO_RUBRICA', '1')
            norm_cal = dict_rubricas.get(nrc, {}).get('ESTADO_CALIFICACION', '1')
            
            # Fetch from Repo
            repo_rub = dict_repotenciada.get(nrc, {}).get('ESTADO_RUBRICA', '1')
            repo_cal = dict_repotenciada.get(nrc, {}).get('ESTADO_CALIFICACION', '1')
            
            # Fetch from Retro
            retro_estado = dict_retro.get(nrc, {}).get('ESTADO_RETROALIMENTACION', '1')

            # Fetch from Revision (Creatividad y Minuciosidad)
            cre = dict_revision.get(nrc, {}).get('CREATIVIDAD', 1)
            minu = dict_revision.get(nrc, {}).get('MINUCIOSIDAD', 1)

            # Calcular max para rubrica y calificacion
            f_rub = max(clean_score(norm_rub), clean_score(repo_rub))
            f_cal = max(clean_score(norm_cal), clean_score(repo_cal))
            f_ret = clean_score(retro_estado)
            
            f_cre = clean_score(cre)
            f_minu = clean_score(minu)
            
            total = f_cre + f_rub + f_minu + f_cal + f_ret
            
            obs = generate_observation(f_cre, f_rub, f_minu, f_cal, f_ret)

            row_out = base_row.copy()
            row_out['CREATIVIDAD'] = str(f_cre)
            row_out['RUBRICA'] = str(f_rub)
            row_out['MINUCIOSIDAD'] = str(f_minu)
            row_out['CALIFICACIONES'] = str(f_cal)
            row_out['RETROALIMENTACION'] = str(f_ret)
            row_out['TOTAL'] = str(total)
            row_out['OBSERVACIONES'] = obs
            
            # Ensure we only write fields that are in out_fields
            filtered_row = {k: v for k, v in row_out.items() if k in out_fields}
            
            writer.writerow(filtered_row)

    print("\n-----------------------------------------")
    print(f"✅ Integración completada exitosamente.")
    print(f"Archivo generado: {out_file}")
    if client:
        print("Las observaciones fueron generadas usando Inteligencia Artificial.")
    else:
        print("AI NO configurada, se utilizó fallback offline (si deseas IA exporta la variable OPENAI_API_KEY).")
    
if __name__ == '__main__':
    main()
