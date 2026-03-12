"""
OMR Processor v4 — HoughCircles + row_tol adaptativo.
Detecta corretamente 26 questões com 4 alternativas cada.
"""

import cv2
import numpy as np
import base64
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class OMRResult:
    success: bool
    answers: dict
    total_questions: int
    score: Optional[int] = None
    score_total: Optional[int] = None
    debug_image_b64: Optional[str] = None
    error: Optional[str] = None
    warnings: list = field(default_factory=list)

    def to_dict(self):
        return {
            "success": self.success,
            "answers": self.answers,
            "total_questions": self.total_questions,
            "score": self.score,
            "score_total": self.score_total,
            "debug_image_b64": self.debug_image_b64,
            "error": self.error,
            "warnings": self.warnings or [],
        }


# ── Perspectiva ───────────────────────────────────────────────────────────────

def order_points(pts):
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)];  rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]; rect[3] = pts[np.argmax(diff)]
    return rect


def four_point_transform(image, pts):
    rect = order_points(pts)
    tl, tr, br, bl = rect
    maxW = max(int(np.linalg.norm(br-bl)), int(np.linalg.norm(tr-tl)))
    maxH = max(int(np.linalg.norm(tr-br)), int(np.linalg.norm(tl-bl)))
    dst  = np.array([[0,0],[maxW-1,0],[maxW-1,maxH-1],[0,maxH-1]], dtype="float32")
    return cv2.warpPerspective(image, cv2.getPerspectiveTransform(rect, dst), (maxW, maxH))


def find_sheet_contour(gray_enh, image_area):
    blurred = cv2.GaussianBlur(gray_enh, (5, 5), 0)
    thr = cv2.adaptiveThreshold(blurred, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 15, 4)
    contours, _ = cv2.findContours(thr, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in sorted(contours, key=cv2.contourArea, reverse=True)[:8]:
        if cv2.contourArea(c) < image_area * 0.08:
            continue
        peri   = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.02 * peri, True)
        if len(approx) == 4:
            return approx
    return None


# ── Pré-processamento ─────────────────────────────────────────────────────────

def preprocess(image):
    gray  = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(gray)


# ── Detecção de círculos ──────────────────────────────────────────────────────

def detect_circles(enh):
    h, w  = enh.shape
    short = min(h, w)
    min_r = max(6,  int(short * 0.012))
    max_r = max(20, int(short * 0.040))

    blur    = cv2.GaussianBlur(enh, (9, 9), 2)
    circles = cv2.HoughCircles(
        blur, cv2.HOUGH_GRADIENT,
        dp=1.2, minDist=int(min_r * 1.6),
        param1=50, param2=20,
        minRadius=min_r, maxRadius=max_r
    )
    if circles is None:
        return []

    result = []
    for (cx, cy, r) in circles[0]:
        cx, cy, r = int(cx), int(cy), int(r)
        mask = np.zeros(enh.shape, dtype="uint8")
        cv2.circle(mask, (cx, cy), max(r-1, 1), 255, -1)
        mean_g = cv2.mean(enh, mask=mask)[0]
        result.append({
            "cx": cx, "cy": cy, "r": r,
            "dark_score": 1.0 - mean_g / 255.0,
            "mean_g": mean_g,
        })
    return result


# ── Estimativa de row_tol ─────────────────────────────────────────────────────

def estimate_row_tolerance(bubbles):
    """
    Estima a tolerância vertical correta analisando os gaps entre Y vizinhos.
    - Dentro de uma linha: gap pequeno (< 10px normalmente)
    - Entre linhas: gap maior (~20-40px)
    Retorna um valor entre os dois grupos.
    """
    if len(bubbles) < 4:
        return 15  # fallback

    ys = sorted([b["cy"] for b in bubbles])
    gaps = np.diff(ys)
    gaps = gaps[gaps > 0]  # ignora gaps zero

    if len(gaps) == 0:
        return 15

    # Dois grupos de gaps: intra-linha (pequenos) e inter-linha (grandes)
    # Encontra o "vale" na distribuição
    median_gap = np.median(gaps)

    # Gaps pequenos = dentro da linha
    intra = gaps[gaps <= median_gap * 1.5]
    inter = gaps[gaps > median_gap * 1.5]

    if len(intra) > 0 and len(inter) > 0:
        max_intra = np.percentile(intra, 90)
        min_inter = np.percentile(inter, 10)
        tol = (max_intra + min_inter) / 2
    else:
        tol = median_gap * 0.8

    return max(8, min(tol, 20))  # clampa entre 8 e 20px


# ── Clustering em grid ────────────────────────────────────────────────────────

def cluster_into_grid(bubbles, num_questions, num_choices=4):
    if not bubbles:
        return {}

    row_tol = estimate_row_tolerance(bubbles)

    sorted_b = sorted(bubbles, key=lambda b: (b["cy"], b["cx"]))
    rows, cur = [], [sorted_b[0]]
    for b in sorted_b[1:]:
        row_cy = np.mean([bb["cy"] for bb in cur])
        if abs(b["cy"] - row_cy) <= row_tol:
            cur.append(b)
        else:
            rows.append(cur)
            cur = [b]
    rows.append(cur)

    # Ordenar cada linha por X
    for r in rows:
        r.sort(key=lambda b: b["cx"])

    # Filtrar apenas linhas com tamanho correto (num_choices ± 1)
    good_rows = [r for r in rows if num_choices - 1 <= len(r) <= num_choices + 1]

    # Se não tiver boas linhas suficientes, relaxa o filtro
    if len(good_rows) < num_questions // 2:
        good_rows = [r for r in rows if len(r) >= 2]

    # Pegar as primeiras num_questions linhas (de cima para baixo)
    good_rows.sort(key=lambda r: np.mean([b["cy"] for b in r]))
    selected = good_rows[:num_questions]

    grid = {}
    for q_idx, row in enumerate(selected):
        grid[q_idx] = {c_idx: b for c_idx, b in enumerate(row[:num_choices])}
    return grid


# ── Respostas ─────────────────────────────────────────────────────────────────

def determine_answers(grid, abs_thr=0.42):
    """
    Usa limiar RELATIVO por linha: a bolha mais escura vence
    se seu dark_score superar o limiar absoluto E for a mais escura da linha.
    """
    letters = ["A", "B", "C", "D"]
    answers = {}

    for q_idx in sorted(grid.keys()):
        row   = grid[q_idx]
        q_num = q_idx + 1
        if not row:
            answers[q_num] = None
            continue

        scores = sorted([(ci, b["dark_score"]) for ci, b in row.items()],
                        key=lambda s: -s[1])
        best_ci, best_s = scores[0]

        if best_s < abs_thr:
            answers[q_num] = None
        else:
            answers[q_num] = letters[best_ci] if best_ci < len(letters) else None

    return answers


# ── Debug ─────────────────────────────────────────────────────────────────────

def draw_debug(image, grid, answers):
    debug   = image.copy()
    letters = ["A", "B", "C", "D"]
    for q_idx, row in grid.items():
        q_num  = q_idx + 1
        chosen = answers.get(q_num)
        for c_idx, b in row.items():
            cx, cy, r = b["cx"], b["cy"], b["r"] + 2
            letter    = letters[c_idx] if c_idx < len(letters) else "?"
            is_ans    = chosen == letter
            cv2.circle(debug, (cx, cy), r,
                       (0, 220, 80) if is_ans else (180, 80, 20),
                       3 if is_ans else 1)
            cv2.putText(debug, f"{b['dark_score']:.2f}",
                        (cx-14, cy+r+11), cv2.FONT_HERSHEY_SIMPLEX, 0.28, (200,200,0), 1)
            cv2.putText(debug, f"Q{q_num}{letter}",
                        (cx-14, cy-r-3),  cv2.FONT_HERSHEY_SIMPLEX, 0.28, (255,255,0), 1)
    return debug


def image_to_b64(img):
    _, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 82])
    return base64.b64encode(buf).decode("utf-8")


# ── Entrada principal ─────────────────────────────────────────────────────────

def process_answer_sheet(
    image_bytes: bytes,
    num_questions: int = 26,
    answer_key: dict = None,
    generate_debug: bool = True,
) -> OMRResult:

    warnings = []

    nparr = np.frombuffer(image_bytes, np.uint8)
    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if image is None:
        return OMRResult(success=False, answers={}, total_questions=0,
                         error="Não foi possível decodificar a imagem.")

    h, w = image.shape[:2]
    if max(h, w) > 1600:
        s = 1600 / max(h, w)
        image = cv2.resize(image, (int(w*s), int(h*s)))

    enh   = preprocess(image)
    sheet = find_sheet_contour(enh, image.shape[0] * image.shape[1])

    work_img = image
    work_enh = enh

    if sheet is not None:
        pts      = sheet.reshape(4, 2).astype("float32")
        work_img = four_point_transform(image, pts)
        work_enh = preprocess(work_img)
    else:
        warnings.append(
            "Bordas do cartão não detectadas — usando imagem completa. "
            "Enquadre bem o cartão para melhores resultados."
        )

    bubbles = detect_circles(work_enh)

    if len(bubbles) < num_questions * 2:
        warnings.append(
            f"Apenas {len(bubbles)} bolhas detectadas (esperado ≥ {num_questions*2}). "
            "Dicas: foto frontal, boa iluminação, caneta preta bem preenchida."
        )

    grid    = cluster_into_grid(bubbles, num_questions)
    answers = determine_answers(grid)

    score = score_total = None
    if answer_key:
        score       = sum(1 for q, a in answers.items() if a and answer_key.get(q) == a)
        score_total = len(answer_key)

    debug_b64 = None
    if generate_debug:
        debug_b64 = image_to_b64(draw_debug(work_img, grid, answers))

    return OMRResult(
        success=True,
        answers=answers,
        total_questions=len(answers),
        score=score,
        score_total=score_total,
        debug_image_b64=debug_b64,
        warnings=warnings,
    )
