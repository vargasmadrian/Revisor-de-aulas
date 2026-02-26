import csv
import time
import os
from playwright.sync_api import sync_playwright

def val_to_text(val):
    try:
        val = int(float(val))
    except:
        val = 1
        
    if val >= 4:
        return "Cumplimiento óptimo"
    elif val == 3:
        return "Nivel importante de cumplimiento"
    elif val == 2:
        return "Cumplimiento Mínimo"
    else:
        return "No cumplimiento"

def val_to_index(val):
    # Ayuda visual: opción 1 = Óptimo, 2 = Importante, 3 = Mínimo, 4 = No cumplimiento
    try:
        val = int(float(val))
    except:
        val = 1
    
    if val >= 4:
        return 0
    elif val == 3:
        return 1
    elif val == 2:
        return 2
    else:
        return 3

def run():
    # La ruta asume que aulas_integradas está un nivel superior, en la carpeta de integración
    csv_path = "../integracion de csv/aulas_integradas.csv"
    if not os.path.exists(csv_path):
        print(f"Error: No se encuentra {csv_path}")
        return

    teachers = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            teachers.append(row)

    # Procesar todos los docentes (ajustable si se necesita saltar encabezados adicionales, pero csv.DictReader ya lo maneja)
    teachers_to_process = teachers

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        print("Abre el navegador y dirígete a la plataforma Banner.")
        max_retries = 3
        for attempt in range(max_retries):
            try:
                print(f"Intento {attempt + 1} de cargar la página...")
                # Usamos commit para que no se quede pegado esperando que carguen todos los scripts del dashboard
                page.goto("https://intranet2.pucese.edu.ec/evaluaciones/docentes/dashboard", timeout=60000, wait_until="commit")
                break # Éxito
            except Exception as e:
                print(f"Advertencia en goto (intento {attempt + 1}): {e}")
                if attempt < max_retries - 1:
                    print("Reintentando en 5 segundos...")
                    time.sleep(5)
                else:
                    print("No se pudo cargar la página después de varios intentos. Verifica tu conexión a la VPN o intranet.")
        
        print("\n*** INICIANDO SESIÓN AUTOMÁTICAMENTE ***")
        try:
            # Esperar a ver si redirige al login de Microsoft u otro
            # Primero usuario
            email_input = page.locator("input[type='email'], input[name='loginfmt'], input[name='username']").first
            email_input.wait_for(timeout=60000) # Damos hasta 60s para que cargue la página inicial de login
            email_input.fill("agvargasmachuca@pucese.edu.ec")
            
            # Click siguiente si existe (flujo Microsoft)
            next_btn = page.locator("input[type='submit'], button[type='submit']").filter(has_text="Siguiente").first
            if next_btn.is_visible():
                next_btn.click()
                time.sleep(2)
            
            # Luego contraseña
            pass_input = page.locator("input[type='password'], input[name='passwd']").first
            pass_input.wait_for(timeout=20000)
            pass_input.fill("Pucese_55798982")
            
            # Click login/submit
            submit_btn = page.locator("input[type='submit'], button[type='submit']").first
            submit_btn.click()
            
            print("\n=======================================================")
            print(">>> REVISA TU CELULAR <<<")
            print("Contraseña enviada. Por favor, aprueba el inicio de sesión (2FA) en tu aplicación de Microsoft Authenticator.")
            print("Tienes hasta 2 minutos para aprobarlo...")
            print("=======================================================\n")
            
            # Click "Mantener sesión iniciada" si aparece (flujo Microsoft)
            try:
                stay_signed_in = page.locator("input[type='submit'], button[type='submit']").filter(has_text="Sí").first
                stay_signed_in.wait_for(timeout=120000) # Esperamos hasta 2 minutos por el 2FA
                stay_signed_in.click()
            except Exception as e:
                print("No se detectó la pantalla 'Mantener sesión iniciada' después del 2FA o el tiempo expiró.")
                
            print("Login completado. Esperando a que cargue el portal de docentes (máximo 60s)...")
            page.wait_for_url("https://intranet2.pucese.edu.ec/evaluaciones/docentes/dashboard*", timeout=60000)
            
        except Exception as e:
            print(f"Error o timeout en login automático: {e}")
            print("Por favor, completa el login manualmente si es necesario.")
            input("Presiona ENTER aquí cuando veas la barra de búsqueda de docentes...")

        for idx, row in enumerate(teachers_to_process):
            docente_raw = row.get('DOCENTE', '')
            # En CSV es ACOSTA/GANAN, en el sistema es con espacio
            docente = docente_raw.replace('/', ' ')
            
            print(f"\n[{idx+1}/{len(teachers_to_process)}] Evaluando a: {docente} (Fila real CSV: {idx + 2})")

            # 1. Buscar docente
            try:
                # Localizar el input de búsqueda interactiva
                search_input = page.locator("input[placeholder*='apellidos y nombres'], input[type='text']")
                if search_input.count() > 0:
                    search_input.first.click()
                    search_input.first.fill("")
                    time.sleep(0.5)
                    search_input.first.fill(docente)
                    time.sleep(2) # Esperar a que la lista se cargue y filtre
                else:
                    print("  -> Barra de búsqueda no detectada. Búscalo manualmente en la web externa.")
            except Exception as e:
                print(f"  -> Error al buscar automático: {e}")

            print("  Por favor, ubica al docente en la tabla web y dale click al botón 'Evaluar'.")
            
            # Intentar detectar automáticamente el botón "Evaluar"
            try:
                # El componente de tabla suele tener un botón u enlace para la acción
                # Buscamos botones que contengan texto como Evaluar, Editar, Ver
                botones_accion = page.locator("button, a").filter(has_text="Evaluar").or_(
                    page.locator("button, a").filter(has_text="Editar")
                ).or_(
                    page.locator("button, a").filter(has_text="Ver")
                )
                
                # Esperar a ver si aparece alguno de estos botones en la tabla filtrada
                botones_accion.first.wait_for(timeout=3000)
                
                texto_boton = botones_accion.first.inner_text().strip().lower()
                if "evaluar" in texto_boton:
                    print(f"  -> Botón '{texto_boton}' encontrado. Abriendo evaluación...")
                    botones_accion.first.click()
                    time.sleep(1) # Esperar al modal
                else:
                    print(f"  [SALTO] El docente ya fue evaluado (Botón dice '{texto_boton}'). Saltando...")
                    # Limpiar búsqueda y continuar
                    try:
                        search_input = page.locator("input[placeholder*='apellidos y nombres'], input[type='text']").first
                        search_input.click()
                        search_input.fill("")
                        time.sleep(0.5)
                    except:
                        pass
                    continue
            except Exception as e:
                print(f"  [!] No se pudo determinar el estado de evaluación en la tabla. Saltando por precaución. (Error: {e})")
                continue
            # 2. Llenar modal de evaluación
            # Definir qué columna CSV va a qué texto/pregunta en la pantalla
            questions = [
                ("recursos y materiales didácticos", val_to_text(row['CREATIVIDAD'])),
                ("instrumentos de evaluación", val_to_text(row['RUBRICA'])),
                ("contenidos de aprendizaje de manera estructurada", val_to_text(row['MINUCIOSIDAD'])),
                ("libreta de calificaciones", val_to_text(row['CALIFICACIONES'])),
                ("retroalimentación de las actividades", val_to_text(row['RETROALIMENTACION']))
            ]

            print(f"  > Notas a inyectar: Aut:{row['CREATIVIDAD']}, Rub:{row['RUBRICA']}, Min:{row['MINUCIOSIDAD']}, Cal:{row['CALIFICACIONES']}, Ret:{row['RETROALIMENTACION']}")

            answers = [
                row['CREATIVIDAD'],
                row['RUBRICA'],
                row['MINUCIOSIDAD'],
                row['CALIFICACIONES'],
                row['RETROALIMENTACION']
            ]
            
            # Buscar todos los selectores basándonos en el HTML proporcionado (<select class="form-select">)
            dropdowns = page.locator("select.form-select")
            
            print(f"  > Buscando los desplegables en la ventana...")
            try:
                dropdowns.first.wait_for(timeout=3000)
            except:
                pass
                
            count = dropdowns.count()
            print(f"  > Se detectaron {count} desplegables de calificación.")
            
            for i, val in enumerate(answers):
                if i < count:
                    try:
                        # Asegurar de tener base numérica
                        try:
                            num_val = int(float(val))
                        except:
                            num_val = 1
                            
                        print(f"    - Inyectando valor '{num_val}' en el desplegable {i+1}...")
                        dropdowns.nth(i).select_option(value=str(num_val))
                        time.sleep(0.5)
                    except Exception as e:
                        print(f"      [!] Fallo seleccionando: {e}")
                else:
                    print(f"    - Falta el desplegable {i+1}, la detección falló.")

            print("  ---")
            print(f"  -> Notas inyectadas para {docente}. Confirmando...")
            
            # 3. Click Confirmar Automático
            try:
                # El botón es disabled si no ha llenado todo, pero nuestro script asume que los llenó.
                confirm_btn = page.locator("button.btn-primary:has-text('Confirmar')").first
                confirm_btn.wait_for(state="visible", timeout=3000)
                
                if not confirm_btn.is_disabled():
                    confirm_btn.click()
                    print("  [EXITO] Evaluación confirmada y guardada.")
                    time.sleep(3) # Esperar a que la petición de subida termine y el modal se cierre
                else:
                    print("  [ERROR] El botón Confirmar está deshabilitado. Quizás faltó un campo por llenar.")
                    # Como es automático, si falla, tratamos de cerrar el modal con "Cancelar" para poder continuar
                    cancel_btn = page.locator("button.btn-secondary:has-text('Cancelar')").first
                    if cancel_btn.is_visible():
                        cancel_btn.click()
                        time.sleep(1)
            except Exception as e:
                print(f"  [ERROR] Fallo presionar Confirmar: {e}")
                # Cerrar modal forzadamente si sigue abierto
                try:
                    page.locator("button.btn-close").first.click()
                except:
                    pass
            
            # Limpiar barra de búsqueda para el siguiente
            try:
                search_input = page.locator("input[placeholder*='apellidos y nombres'], input[type='text']").first
                search_input.click()
                search_input.fill("")
                time.sleep(1)
            except:
                pass

        print(f"\n*** Procesamiento masivo de {len(teachers_to_process)} docentes completado. ***")
        browser.close()

if __name__ == "__main__":
    run()
