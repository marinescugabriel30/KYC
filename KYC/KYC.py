import cv2
import numpy as np
import os
from PIL import Image
import pytesseract
import re
from datetime import datetime

#Cai imagini
selfie_path = r"C:\Users\Gabi\PycharmProjects\KYC\Selfie.jpg"  # calea catre imaginea selfie
ci_path = r"C:\Users\Gabi\PycharmProjects\KYC\CI.jpg"          # calea catre imaginea CI
factura_path = r"C:\Users\Gabi\PycharmProjects\KYC\Factura.jpg"  # calea catre imaginea selfie

#Verifica existenta fisierelor
if not os.path.exists(selfie_path) or not os.path.exists(ci_path):
    raise FileNotFoundError("Nu am gasit una din imagini.")  # verifica daca fisierele exista

#Incarca imagini grayscale
selfie_img = cv2.imread(selfie_path, cv2.IMREAD_GRAYSCALE)  # citeste selfie ca imagine grayscale
ci_img = cv2.imread(ci_path, cv2.IMREAD_GRAYSCALE)          # citeste CI ca imagine grayscale

#Detectie fete (Haar)
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')  # incarca detectorul Haar
faces_selfie = face_cascade.detectMultiScale(selfie_img, scaleFactor=1.1, minNeighbors=5)          # detecteaza fete in selfie
faces_ci = face_cascade.detectMultiScale(ci_img, scaleFactor=1.1, minNeighbors=5)                  # detecteaza fete in CI

if len(faces_selfie) == 0 or len(faces_ci) == 0:
    print("Nu s-au detectat fete in una din imagini.")  # daca nu s-a detectat fata in una din imagini
    exit()

(x1, y1, w1, h1) = faces_selfie[0]  # coordonatele primei fete detectate in selfie
(x2, y2, w2, h2) = faces_ci[0]      # coordonatele primei fete detectate in CI

#Comparare simpla fete (100x100)
face_selfie = cv2.resize(selfie_img[y1:y1+h1, x1:x1+w1], (100, 100))  # extrage si resize la 100x100 fata din selfie
face_ci = cv2.resize(ci_img[y2:y2+h2, x2:x2+w2], (100, 100))           # extrage si resize la 100x100 fata din CI
diff = np.mean(np.abs(face_selfie.astype("float") - face_ci.astype("float")))  # calculeaza diferenta medie pixel cu pixel
threshold = 150  # prag pentru considerarea fetelor identice
match_text = "Fetele coincid!" if diff < threshold else "Fetele NU coincid!"  # determina daca fetele coincid

#Deseneaza dreptunghiuri si text
cv2.rectangle(selfie_img, (x1, y1), (x1+w1, y1+h1), (0, 255, 0), 2)  # deseneaza dreptunghi pe selfie
cv2.putText(selfie_img, match_text, (x1, y1-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)  # scrie text pe selfie
cv2.rectangle(ci_img, (x2, y2), (x2+w2, y2+h2), (0, 255, 0), 2)     # deseneaza dreptunghi pe CI
cv2.putText(ci_img, match_text, (x2, y2-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)  # scrie text pe CI

#OCR (Tesseract)
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"  # setare path Tesseract
ci_text_img = Image.open(ci_path)  # deschide imaginea CI cu PIL
custom_config = r'--oem 3 --psm 6'  # setare mod OCR
text = pytesseract.image_to_string(ci_text_img, config=custom_config)  # extrage text din imagine
#Desfasuram lista de linii
lines = []
for l in text.splitlines():  # parcurge fiecare linie din textul OCR
    l = l.strip()  # elimina spatiile de la inceput si sfarsit
    if l != "":    # ignora liniile goale
        lines.append(l)  # adauga linia curata in lista lines

ignore_tokens = {  # tokenuri care nu reprezinta nume utile
    "ROMANIA", "ROMANIA/ROMANIE", "CARTE", "IDENTITATE", "IDENTITATEA",
    "SERIA", "NR", "NR.", "CNP", "AUTORITATEA", "EMITENT", "VALABIL",
    "VALID", "DATA", "ELIBERARE", "BUCURESTI", "MINISTERUL", "TRANSPORT",
    "NUMAR"
}

#Construim lista utila
candidates = []
for idx, l in enumerate(lines):  # parcurge liniile cu index
    up = l.upper()  # transforma in majuscule
    if len(up) < 3:  # ignora liniile foarte scurte
        continue
    if re.search(r'\d', up) and not re.search(r'[A-Z\- ]', up):  # ignora liniile care contin doar cifre
        continue
    skip = False
    for tok in ignore_tokens:  # verifica daca linia contine vreun token de ignorat
        if tok in up:
            skip = True
            break
    if skip:  # sare peste linia de ignorat
        continue
    candidates.append((idx, l, up))  # adauga linia valabila ca si candidat

#Extrage nume si prenume
nume = "N/A"
prenume = "N/A"
nume_complet = "N/A"

def looks_like_name(s):  # functie care verifica daca o linie seamana cu un nume
    if re.search(r'\d', s):  # daca contine cifre, nu e nume
        return False
    if re.search(r'[A-Za-zĂÂÎȘȚăâîșț\-]', s) is None:  # daca nu contine litere, nu e nume
        return False
    tokens = re.split(r'[\s\-]+', s.strip())  # imparte linia in cuvinte/tokens
    filtered_tokens = []
    for t in tokens:  # filtreaza tokenurile scurte
        if len(t) >= 2:
            filtered_tokens.append(t)
    tokens = filtered_tokens
    return len(tokens) >= 1  # daca exista cel putin un token valid, e considerat nume

for idx, orig, up in candidates:  # parcurge candidatii
    if looks_like_name(orig):  # verifica daca linia ar putea fi nume
        cleaned = re.sub(r"[^A-Za-zĂÂÎȘȚăâîșț\- ]", "", orig).strip()  # curata caractere speciale
        parts = cleaned.split()  # imparte linia curata in cuvinte
        if len(parts) > 0:
            nume = parts[0].upper()  # primul cuvant devine nume
        prenume_idx = idx + 2  # presupunem ca prenumele e 2 linii mai jos
        if prenume_idx < len(lines):
            prenume_line = lines[prenume_idx]
            prenume_cleaned = re.sub(r"[^A-Za-zĂÂÎȘȚăâîșț\- ]", "", prenume_line).strip()  # curata prenumele
            prenume = prenume_cleaned.upper()
        if prenume != "N/A":
            nume_complet = f"{nume} {prenume}"  # concateneaza nume si prenume
        else:
            nume_complet = nume
        break  # odata gasit numele, iesim din bucla

#Extrage CNP si data
cnp_match = re.search(r'\b\d{13}\b', text)  # cauta un sir de 13 cifre (CNP)
cnp = cnp_match.group(0) if cnp_match else "N/A"

dob_match = re.search(r'\b(\d{2}[./]\d{2}[./]\d{4})\b', text)  # cauta data in format dd.mm.yyyy
dob = dob_match.group(1) if dob_match else "N/A"

#Extrage seria si numarul CI
serie = "N/A"
numar = "N/A"

#Cautam tiparul: doua litere urmate de spatiu si 6 cifre
matches = re.findall(r'\b([A-Z]{2})\s*(\d{6})\b', text.upper())
for s, n in matches:
    if s not in ignore_tokens:  # verificam sa nu fie un token de ignorat
        serie = s
        numar = n
        break  # luam primul match valid


# Functie pentru validarea numelui si prenumelui in textul OCR
def validate_name_in_text(nume, prenume, text):
    # Verifica daca numele sau prenumele lipsesc
    if nume == "N/A" or prenume == "N/A":
        return False

    # Verifica numele: trebuie sa apara de cel putin 2 ori
    nume_upper = nume.upper()
    text_upper = text.upper()
    nume_count = text_upper.count(nume_upper)
    if nume_count < 2:
        return False

    # Desparte prenumele pe spatii sau cratime
    prenume_parts = []
    tokens = re.split(r'[\s\-]+', prenume)
    for t in tokens:
        t = t.strip()
        if t != "":
            prenume_parts.append(t)

    # Verifica fiecare componenta a prenumelui: fiecare trebuie sa apara de cel putin 2 ori
    for part in prenume_parts:
        part_upper = part.upper()
        part_count = text_upper.count(part_upper)
        if part_count < 2:
            return False

    # Daca totul e ok
    return True

#Functii de validare
def validate_serie_numar(serie, numar, text):
    if serie == "N/A" or numar == "N/A":
        return False, "Serie sau numar lipsa"
    # Concatenam seria si numarul
    combined = serie + numar
    # Eliminam spatiile din text pentru comparatie
    text_no_spaces = text.replace(" ", "")
    if combined in text_no_spaces:
        return True
    else:
        return False

def validate_cnp(cnp):
    if re.fullmatch(r'\d{13}', cnp):  # verifica daca CNP are exact 13 cifre
        return True
    else:
        return False

def validate_expiry(date_str):
    try:
        exp_date = datetime.strptime(date_str, '%d.%m.%Y')  # converteste data in obiect datetime
        today = datetime.today()
        if exp_date >= today:  # verifica daca CI este inca valabil
            return True
        else:
            return False
    except:
        return False  # returneaza fals daca data nu e valida

def validate_id(cnp, dob, nume, prenume, face_match):
    if not validate_cnp(cnp):  # CNP invalid
        return False, "CNP invalid"
    if not validate_expiry(dob):  # CI expirat
        return False, "CI expirat"
    if face_match != "Fetele coincid!":  # fata selfie nu corespunde cu CI
        return False, "Selfie nu corespunde cu CI"
    if nume == "N/A" or prenume == "N/A":  # lipsa nume sau prenume
        return False, "Nume sau prenume lipsa"
    if not validate_name_in_text(nume, prenume, text):  # verificare nume/prenume in text
        return False, "Validare nume nereusita"
    if not validate_serie_numar(serie, numar, text):  # verificare serie si numar
        return False, "Validare serie si numar nereusita"
    return True, "Validare reusita"  # toate validari trecute cu succes

#Validare CI
valid, reason = validate_id(cnp, dob, nume, prenume, match_text)  # ruleaza validarea completa

#Afisare rezultate
print("\nRezultate extrase:")
print("Nume:", nume)
print("Prenume:", prenume)
print("Nume complet:", nume_complet)
print("CNP:", cnp)
print("Serie CI:", serie)
print("Numar CI:", numar)
print("Data valabilitate:", dob)
print("Fata potrivita:", match_text)
print("Rezultat validare CI:", valid, "-", reason)

#Afisare imagini
cv2.imshow("Selfie", selfie_img)
cv2.imshow("CI", ci_img)
cv2.waitKey(0)
cv2.destroyAllWindows()

#Functie pentru preprocesare imagine factura
def preprocess_image_for_ocr(path):
    img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    # Creste contrastul si claritatea
    img = cv2.convertScaleAbs(img, alpha=1.5, beta=30)  # alpha = contrast, beta = luminozitate
    # Optional: aplicam threshold pentru text mai clar
    _, img = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return Image.fromarray(img)

def extract_name_from_invoice(text):
    """
    Extrage numele complet din textul unei facturi
    pe baza tiparului: 'Nume Prenume , domiciliat'
    """
    # Cautam tiparul: orice caractere urmate de ', domiciliat'
    match = re.search(r'([A-Za-zĂÂÎȘȚăâîșț\- ]+)[\s_]*,\s*domiciliat', text)
    if match:
        name = match.group(1).strip()          # extrage grupul capturat
        name = re.sub(r'[_]+', '', name)       # elimina underscore daca exista
        return name
    else:
        return "N/A"


# Functie pentru extragerea seriei si numarului CI din text OCR
def extract_serie_numar(text):
    serie = "N/A"
    numar = "N/A"

    # Cautam SERIA
    m_serie = re.search(r'\bSERIA\b\s*([A-Z]{2})', text.upper())
    if m_serie:
        serie = m_serie.group(1)

    # Cautam NR
    m_numar = re.search(r'\bNR\.\s*(\d{6})\b', text.upper())
    if m_numar:
        numar = m_numar.group(1)

    return serie, numar

#OCR si extragere date din factura
factura_preprocessed = preprocess_image_for_ocr(factura_path)
factura_text = pytesseract.image_to_string(factura_preprocessed, config=custom_config)

# Extrage numele complet din text
factura_nume_complet = extract_name_from_invoice(factura_text)

# Impartim numele complet in nume si prenume
if factura_nume_complet != "N/A":
    parts = factura_nume_complet.split()
    factura_nume = parts[0] # primul cuvant = nume
    factura_nume = factura_nume.upper()
    factura_prenume = " ".join(parts[1:])   # restul = prenume
    factura_prenume = factura_prenume.upper()
else:
    factura_nume = "N/A"
    factura_prenume = "N/A"

# Extragem CNP
factura_cnp_match = re.search(r'\b\d{13}\b', factura_text)
factura_cnp = factura_cnp_match.group(0) if factura_cnp_match else "N/A"

# Extragem seria si numarul CI
factura_serie, factura_numar = extract_serie_numar(factura_text)

# Afisam rezultatele extrase din factura
print("\nRezultate extrase din factura:")
print("Nume:", factura_nume)
print("Prenume:", factura_prenume)
print("CNP:", factura_cnp)
print("Serie CI:", factura_serie)
print("Numar CI:", factura_numar)

ci_data = {
    "nume": nume,
    "prenume": prenume,
    "cnp": cnp,
    "serie": serie,
    "numar": numar
}

factura_data = {
    "nume": factura_nume,
    "prenume": factura_prenume,
    "cnp": factura_cnp,
    "serie": factura_serie,
    "numar": factura_numar
}

# Verificare KYC
if ci_data == factura_data:
    print("\nRezultat KYC: True - toate campurile coincid")
else:
    mismatches = []
    for k in ci_data:
        if ci_data[k] != factura_data[k]:
            mismatches.append(k)
    print("\nRezultat KYC: False - diferente la campurile:", ", ".join(mismatches))


