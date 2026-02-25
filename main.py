import csv
import time
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

USERNAME = "unidad.innovacion@pucese.edu.ec"
PASSWORD = "Un1d4d.2024"

# 4 = tiene rúbrica, 2 = rúbrica básica (guía de evaluación), 1 = no tiene rúbrica o no visible, 0 = Aula no encontrada.

def process_courses():
    courses = []
    # Leer el archivo con los NRCs
    with open('aulas.csv', mode='r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            courses.append(row)

    with sync_playwright() as p:
        print("Lanzando el navegador...")
        # headless=False permite ver en tiempo real el proceso y sortear posibles validadores o alertas.
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        print("Iniciando sesión en Moodle...")
        page.goto("https://moodle.pucese.edu.ec/login/index.php")
        
        # Clic en el botón de Microsoft
        try:
            # Esperar a que el botón sea clickeable (usando el rol de link o parte del href para mayor especificidad)
            page.wait_for_selector("a:has-text('Microsoft')", state="visible", timeout=10000)
            page.locator("a:has-text('Microsoft')").first.click()
        except:
            print("No se encontró el botón de Microsoft por texto, intentando por URL de OAuth...")
            time.sleep(2)
            # Alternativa: buscar por el endpoint explícito de Moodle para Microsoft
            page.locator("a[href*='auth/oauth2/login.php']").first.click()
            
        print("Esperando redirección a Microsoft...")
        # Dar tiempo a toda la cadena de redirecciones de Microsoft
        page.wait_for_url("**/login.microsoftonline.com/**", timeout=15000)
        
        print("Completando credenciales...")
        page.wait_for_selector("input[name='loginfmt']", state="visible", timeout=15000)
        # Click y clear manual para evitar que Microsoft borre el campo por ghost typing
        page.locator("input[name='loginfmt']").click()
        page.locator("input[name='loginfmt']").clear()
        time.sleep(0.5)
        page.type("input[name='loginfmt']", USERNAME, delay=100)
        page.locator("input[type='submit']").click()
        
        # Esperar al campo de contraseña
        page.wait_for_selector("input[name='passwd']", state="visible", timeout=10000)
        time.sleep(1.5) # Pausa estricta por animación de Microsoft
        page.locator("input[name='passwd']").click()
        page.locator("input[name='passwd']").clear()
        page.type("input[name='passwd']", PASSWORD, delay=100)
        page.locator("input[type='submit']").click()
        
        # "Mantener iniciada la sesión"
        try:
            page.wait_for_selector("input[id='idSIButton9']", state="visible", timeout=5000)
            page.locator("input[id='idSIButton9']").click()
        except:
            pass

        # Validamos hasta que estemos en la página principal de Moodle
        print("Esperando a cargar el Dashboard de Moodle...")
        try:
            page.wait_for_selector(".userpicture, .search-input-wrapper", timeout=15000)
        except PlaywrightTimeoutError:
            print("Posible chequeo de seguridad de Microsoft. Esperando 45s adiciones para la resolución...")
            page.wait_for_selector(".userpicture, .search-input-wrapper", timeout=45000)
        
        time.sleep(2)
        print("Login exitoso.")

        # Iterar sobre todas las aulas
        total_courses = len(courses)
        for i, course in enumerate(courses):
            nrc = course['NRC']
            print(f"\n[{i+1}/{total_courses}] Revisando NRC: {nrc} ...", end=" ")
            
            # Reset defaults
            course['ESTADO_RUBRICA'] = "1"
            course['ESTADO_CALIFICACION'] = "1"
            
            # 1. Navegar por acceso directo a los resultados de búsqueda de este curso
            try:
                page.goto(f"https://moodle.pucese.edu.ec/course/search.php?search={nrc}", wait_until="domcontentloaded", timeout=15000)
            except:
                print("Aula no encontrada. [Timeout]")
                course['ESTADO_RUBRICA'] = "Aula no encontrada"
                course['ESTADO_CALIFICACION'] = "Aula no encontrada"
                continue
            time.sleep(0.5)
            
            try:
                # Reduce timeout to 1500ms for faster skipping
                page.wait_for_selector(".course-search-result, .coursename a.aalink", timeout=1500)
                time.sleep(0.5)
                
                # Buscamos el link hacia el curso
                course_link = page.locator(".course-search-result a[href*='course/view.php?id='], .coursename a.aalink").first
                
                if not course_link.is_visible():
                    print("Aula no encontrada.")
                    course['ESTADO_RUBRICA'] = "Aula no encontrada"
                    course['ESTADO_CALIFICACION'] = "Aula no encontrada"
                    continue
                
                # 2. Entrar al curso y aislar ID
                course_url = course_link.get_attribute("href")
                true_course_id = course_url.split("id=")[1].split("&")[0]
                print(f"[AULA: {course_url}] ", end="")
                
                # --- NUEVO: Chequeo GLOBAL de Categorías usando el Calificador ---
                grader_report_url = f"https://moodle.pucese.edu.ec/grade/report/grader/index.php?id={true_course_id}"
                try:
                    page.goto(grader_report_url, wait_until="domcontentloaded", timeout=15000)
                    time.sleep(1)
                    
                    cat_headers = page.locator("th.category").count()
                    if cat_headers > 1: # Si hay >1 th.category, hay Parciales definidos
                        course['ESTADO_CALIFICACION'] = "4"
                    else:
                        course['ESTADO_CALIFICACION'] = "1"
                except:
                    print("Error cargando calificador. [Timeout]")
                    course['ESTADO_RUBRICA'] = "Aula no encontrada"
                    course['ESTADO_CALIFICACION'] = "Aula no encontrada"
                    continue
                
                # Volver a la portada del curso para buscar tareas
                try:
                    page.goto(course_url, wait_until="domcontentloaded", timeout=15000)
                except:
                    print("Error cargando portada de curso. [Timeout]")
                    course['ESTADO_RUBRICA'] = "Aula no encontrada"
                    course['ESTADO_CALIFICACION'] = "Aula no encontrada"
                    continue
                time.sleep(0.5)
                
                # 3. Buscar cualquier "Tarea" (mod/assign). Extraemos hasta 3 links.
                try:
                    page.wait_for_selector("a[href*='mod/assign/view.php?id=']", timeout=10000)
                except:
                    pass
                assign_elements = page.locator("a[href*='mod/assign/view.php?id=']")
                count = assign_elements.count()
                print(f"[Tareas: {count}] ", end="")
                
                if count == 0:
                    print("Curso sin tareas evaluables visibles. (1/1)")
                    page.screenshot(path=f"screenshot_error_{nrc}.png", full_page=True)
                    continue
                
                # Recopilamos hasta 3 URLs de tareas
                tareas_evaluadas = []
                for j in range(min(3, count)):
                    tareas_evaluadas.append(assign_elements.nth(j).get_attribute("href"))
                
                has_rubrica = False
                
                for assign_url in tareas_evaluadas:
                    cmid = assign_url.split("id=")[1].split("&")[0]
                    
                    # 4. Ir directo a la página de ajustes de esta tarea
                    settings_url = f"https://moodle.pucese.edu.ec/course/modedit.php?update={cmid}&return=1"
                    try:
                        page.goto(settings_url, timeout=15000)
                    except:
                        continue
                    time.sleep(0.5)
                    
                    # Chequear Rubrica
                    if not has_rubrica:
                        method_select = page.locator("select[name='gradingmethod'], select#id_gradingmethod, select[name='advancedgradingmethod_submissions']").first
                        if method_select.count() > 0:
                            selected_text = method_select.evaluate("el => el.options[el.selectedIndex].text").lower()
                            if "rúbrica" in selected_text or "rubric" in selected_text:
                                has_rubrica = True
                                course['ESTADO_RUBRICA'] = "4"
                                
                        # Guardar fallback desde la vista actual (settings u otra visible)
                        fallback_text = ""
                        if not has_rubrica:
                            fallback_text = page.locator("body").inner_text().lower()
                            
                        # Si method_select no dio 4 (ej. está bloqueado), pasamos a la pestaña de calificador
                        if not has_rubrica:
                            grader_url = f"https://moodle.pucese.edu.ec/mod/assign/view.php?id={cmid}&action=grader"
                            try:
                                page.goto(grader_url, timeout=15000)
                            except:
                                pass
                            try:
                                page.wait_for_selector(".gradingform_rubric, [data-region='rubric']", timeout=5000)
                            except:
                                pass
                            time.sleep(1)
                            
                            if page.locator(".gradingform_rubric, [data-region='rubric']").count() > 0:
                                has_rubrica = True
                                course['ESTADO_RUBRICA'] = "4"
                                
                        # Fallback textual a 3 si Moodle no reconoció Rúbrica oficial (4)
                        if not has_rubrica:
                            if "rúbrica" in fallback_text or "rubrica" in fallback_text or "rubric" in fallback_text:
                                if course['ESTADO_RUBRICA'] == "1":
                                    course['ESTADO_RUBRICA'] = "3"
                    
                    # Si ya conseguimos 4, no hace falta revisar las demás tareas de esta aula
                    if course['ESTADO_RUBRICA'] == "4":
                        break
                        
                print(f"Rúbrica: ({course['ESTADO_RUBRICA']}) | Calificación Categorizada: ({course['ESTADO_CALIFICACION']})")
                    
            except PlaywrightTimeoutError:
                print("Aula no encontrada. [Timeout]")
                course['ESTADO_RUBRICA'] = "Aula no encontrada"
                course['ESTADO_CALIFICACION'] = "Aula no encontrada"
            except Exception as e:
                import traceback
                print(f"Error procesando, asumiendo (1/1). Detalles: {e}")
                course['ESTADO_RUBRICA'] = "1"
                course['ESTADO_CALIFICACION'] = "1"
                
        # 5. Guardar el archivo consolidado al final
        fieldnames = list(courses[0].keys())
        if 'ESTADO_RUBRICA' not in fieldnames:
            fieldnames.append('ESTADO_RUBRICA')
        if 'ESTADO_CALIFICACION' not in fieldnames:
            fieldnames.append('ESTADO_CALIFICACION')
            
        with open('aulas_con_rubricas.csv', mode='w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(courses)
            
        print("\n\nProceso completado.")
        print("Los resultados se han guardado exitosamente en: aulas_con_rubricas.csv")
        browser.close()

if __name__ == "__main__":
    process_courses()
