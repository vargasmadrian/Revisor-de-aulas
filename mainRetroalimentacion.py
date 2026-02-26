import csv
import time
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

USERNAME = "unidad.innovacion@pucese.edu.ec"
PASSWORD = "Un1d4d.2024"

def process_courses():
    courses = []
    # Usar aulas.csv as the base, like in main.py
    try:
        with open('aulas.csv', mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                courses.append(row)
    except FileNotFoundError:
        print("No se encontró aulas.csv")
        return

    # Preparamos el archivo CSV de salida con los headers
    fieldnames = list(courses[0].keys())
    if 'ESTADO_RETROALIMENTACION' not in fieldnames:
        fieldnames.append('ESTADO_RETROALIMENTACION')
    if 'TEXTO_RETROALIMENTACION' not in fieldnames:
        fieldnames.append('TEXTO_RETROALIMENTACION')
        
    with open('aulas_retroalimentacion.csv', mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

    with sync_playwright() as p:
        print("Lanzando el navegador...")
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        
        # Pagina para Moodle Normal
        page_normal = context.new_page()
        # Pagina para Moodle Repotenciada
        page_repo = context.new_page()

        # Login Normal
        print("Iniciando sesión en Moodle Normal...")
        page_normal.goto("https://moodle.pucese.edu.ec/login/index.php")
        try:
            page_normal.wait_for_selector("a:has-text('Microsoft')", state="visible", timeout=10000)
            page_normal.locator("a:has-text('Microsoft')").first.click()
        except:
            print("No se encontró el botón de Microsoft por texto, intentando por URL de OAuth...")
            time.sleep(2)
            page_normal.locator("a[href*='auth/oauth2/login.php']").first.click()
            
        print("Esperando redirección a Microsoft (Normal)...")
        page_normal.wait_for_url("**/login.microsoftonline.com/**", timeout=15000)
        
        print("Completando credenciales...")
        page_normal.wait_for_selector("input[name='loginfmt']", state="visible", timeout=15000)
        page_normal.locator("input[name='loginfmt']").click()
        page_normal.locator("input[name='loginfmt']").clear()
        time.sleep(0.5)
        page_normal.type("input[name='loginfmt']", USERNAME, delay=100)
        page_normal.locator("input[type='submit']").click()
        
        page_normal.wait_for_selector("input[name='passwd']", state="visible", timeout=10000)
        time.sleep(1.5)
        page_normal.locator("input[name='passwd']").click()
        page_normal.locator("input[name='passwd']").clear()
        page_normal.type("input[name='passwd']", PASSWORD, delay=100)
        page_normal.locator("input[type='submit']").click()
        
        try:
            page_normal.wait_for_selector("input[id='idSIButton9']", state="visible", timeout=5000)
            page_normal.locator("input[id='idSIButton9']").click()
        except:
            pass

        print("Esperando a cargar el Dashboard de Moodle Normal...")
        try:
            page_normal.wait_for_selector(".userpicture, .search-input-wrapper", timeout=15000)
        except PlaywrightTimeoutError:
            print("Esperando 45s adiciones...")
            page_normal.wait_for_selector(".userpicture, .search-input-wrapper", timeout=45000)
        time.sleep(2)
        print("Login exitoso en Moodle Normal.")

        # Login Repo
        print("Iniciando sesión en MoodleCR...")
        page_repo.goto("https://moodlecr.pucese.edu.ec/login/index.php")
        try:
            page_repo.wait_for_selector("a:has-text('Microsoft')", state="visible", timeout=10000)
            page_repo.locator("a:has-text('Microsoft')").first.click()
        except:
            try:
                page_repo.locator("a[href*='auth/oauth2/login.php']").first.click()
            except:
                pass
        
        print("Esperando a cargar el Dashboard de MoodleCR...")
        try:
            page_repo.wait_for_selector(".userpicture, .search-input-wrapper", timeout=15000)
            print("Login exitoso en MoodleCR (por SSO).")
        except PlaywrightTimeoutError:
            print("Aviso: MoodleCR tardó en cargar o requiere atención. Posible login fallido.")

        time.sleep(2)

        # Iterar sobre las primeras 20 aulas
        total_courses = len(courses)
        for i, course in enumerate(courses):
            nrc = course.get('NRC')
            if not nrc:
                continue

            print(f"\n[{i+1}/{total_courses}] Revisando NRC: {nrc} ...", end=" ")
            
            # Buscar en normal y luego en repo si no la encuentra
            moodle_domain = "https://moodle.pucese.edu.ec"
            page = page_normal
            
            aula_encontrada = False
            for d_name, d_page, d_domain in [("Normal", page_normal, "https://moodle.pucese.edu.ec"), 
                                             ("Repo", page_repo, "https://moodlecr.pucese.edu.ec")]:
                try:
                    d_page.goto(f"{d_domain}/course/search.php?search={nrc}", wait_until="domcontentloaded", timeout=15000)
                    time.sleep(0.5)
                    try:
                        d_page.wait_for_selector(".course-search-result, .coursename a.aalink", timeout=3000)
                    except TimeoutError:
                        pass
                        
                    course_link = d_page.locator(".course-search-result a[href*='course/view.php?id='], .coursename a.aalink").first
                    if course_link.is_visible():
                        course_url = course_link.get_attribute("href")
                        aula_encontrada = True
                        page = d_page
                        moodle_domain = d_domain
                        print(f"[AULA: {d_name}] ", end="")
                        break
                except Exception as e:
                    pass

            if not aula_encontrada:
                print("Aula no encontrada en ninguno.")
                course['ESTADO_RETROALIMENTACION'] = "1"
                course['TEXTO_RETROALIMENTACION'] = ""
                with open('aulas_retroalimentacion.csv', mode='a', encoding='utf-8', newline='') as f:
                    csv.DictWriter(f, fieldnames=fieldnames).writerow(course)
                continue
                
            true_course_id = course_url.split("id=")[1].split("&")[0]
            
            # Entramos a la portada
            try:
                page.goto(course_url, wait_until="domcontentloaded", timeout=15000)
                time.sleep(0.5)
            except:
                print("Error cargando portada de curso.")
                course['ESTADO_RETROALIMENTACION'] = "1"
                course['TEXTO_RETROALIMENTACION'] = ""
                with open('aulas_retroalimentacion.csv', mode='a', encoding='utf-8', newline='') as f:
                    csv.DictWriter(f, fieldnames=fieldnames).writerow(course)
                continue
                
            # Buscar tareas
            try:
                page.wait_for_selector("a[href*='mod/assign/view.php?id=']", timeout=5000)
            except:
                pass
                
            assign_elements = page.locator("a[href*='mod/assign/view.php?id=']")
            count = assign_elements.count()
            print(f"[Tareas: {count}] ", end="")
            
            if count == 0:
                print("Sin tareas evaluables.")
                course['ESTADO_RETROALIMENTACION'] = "1"
                course['TEXTO_RETROALIMENTACION'] = ""
                with open('aulas_retroalimentacion.csv', mode='a', encoding='utf-8', newline='') as f:
                    csv.DictWriter(f, fieldnames=fieldnames).writerow(course)
                continue
                
            # Recopilamos hasta 3 URLs de tareas
            tareas_evaluadas = []
            for j in range(min(3, count)):
                tareas_evaluadas.append(assign_elements.nth(j).get_attribute("href"))
                
            has_retro = False
            estado_retro = "1"
            retro_final_text = ""
            
            for assign_url in tareas_evaluadas:
                cmid = assign_url.split("id=")[1].split("&")[0]
                
                # Ir al calificador de la tarea
                grader_url = f"{moodle_domain}/mod/assign/view.php?id={cmid}&action=grader"
                try:
                    page.goto(grader_url, wait_until="domcontentloaded", timeout=15000)
                    time.sleep(2.5) # Esperar a que cargue la interfaz React y el editor HTML del calificador
                except:
                    continue
                    
                # Chequear el texto de retroalimentación
                retro_text = ""
                try:
                    # 1. Editor Atto (el más clásico)
                    if page.locator(".editor_atto_content").count() > 0:
                        retro_text = page.locator(".editor_atto_content").first.inner_text()
                    # 2. Editor TinyMCE iframe
                    elif page.locator("iframe.tox-edit-area__iframe").count() > 0:
                        frame = page.frame_locator("iframe.tox-edit-area__iframe").first
                        retro_text = frame.locator("body").inner_text()
                    # 3. Fallback a textareas de retroalimentación o div general
                    else:
                        feedback_area = page.locator("textarea[name*='assignfeedback'], div[data-region='grade-panel'] textarea, .assignfeedback_comments_plugin textarea")
                        if feedback_area.count() > 0:
                            retro_text = feedback_area.first.input_value()
                except:
                    pass
                
                retro_text = retro_text.strip()
                
                # Si no encontramos en el primer estudiante, podríamos intentar darle click a "Siguiente estudiante"
                # Pero para ahorrar tiempo, miraremos si el texto está presente en este.
                
                if len(retro_text) > 8: # Arbitrario para ignorar espacios, puntos o " " vacío.
                    has_retro = True
                    retro_final_text = retro_text.replace('\n', ' ')
                    break
                    
                # Buscar en la página de resumen "action=grading" que muestra la tabla con todos los estudiantes
                # Esto es más seguro porque ahí podemos ver la retroalimentación de TODOS de un vistazo.
                grading_table_url = f"{moodle_domain}/mod/assign/view.php?id={cmid}&action=grading"
                try:
                    page.goto(grading_table_url, wait_until="domcontentloaded", timeout=15000)
                    
                    try:
                        page.wait_for_selector("table.generaltable", timeout=5000)
                    except:
                        pass
                        
                    # Buscar divs con class assignfeedback_comments_plugin
                    feedback_divs = page.locator("div.assignfeedback_comments_plugin")
                    fb_count = feedback_divs.count()
                    for f_idx in range(fb_count):
                        f_text = feedback_divs.nth(f_idx).inner_text().strip()
                        if len(f_text) > 8:
                            has_retro = True
                            retro_final_text = f_text.replace('\n', ' ')
                            break
                except:
                    pass
                    
                if has_retro:
                    break
                    
            if has_retro:
                word_count = len(retro_final_text.split())
                if word_count >= 5:
                    estado_retro = "4"
                else:
                    estado_retro = "3"
                    
                print(f"Retroalimentación: SÍ ({estado_retro}).")
                course['ESTADO_RETROALIMENTACION'] = estado_retro
                course['TEXTO_RETROALIMENTACION'] = retro_final_text[:200] + "..." if len(retro_final_text) > 200 else retro_final_text
            else:
                print(f"Retroalimentación: NO (o no detectada en las primeras 3 tareas).")
                course['ESTADO_RETROALIMENTACION'] = "1"
                course['TEXTO_RETROALIMENTACION'] = ""

            # Guardar el aula actual incrementalmente en el CSV
            with open('aulas_retroalimentacion.csv', mode='a', encoding='utf-8', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writerow(course)
            
        print("\n\nProceso completado.")
        try:
            browser.close()
        except:
            pass

if __name__ == "__main__":
    process_courses()
