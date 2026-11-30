"""Computer Vision service for image quality, blur, and EXIF assessment."""

import io
import logging
from typing import Any

import cv2
import numpy as np
from PIL import ExifTags, Image

from app.modules.vision.schemas import CivicDefectVerification, ImageQualityAssessment

logger = logging.getLogger(__name__)

BLUR_THRESHOLD = 95.0
LOW_LIGHT_THRESHOLD = 35.0
STREET_LIGHTING_LOW_LIGHT_THRESHOLD = 4.0
STREET_LIGHTING_MIN_CONTRAST = 3.0
STREET_LIGHTING_LOW_LIGHT_BLUR_THRESHOLD = 15.0
OVEREXPOSED_THRESHOLD = 235.0
MIN_DIMENSION = 200


def _enhance_low_light_gray(gray: np.ndarray) -> np.ndarray:
    """Apply CLAHE contrast enhancement to a grayscale image for low-light analysis."""
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    return clahe.apply(gray)


def _convert_dms_to_decimal(dms_tuple: tuple, ref: str) -> float | None:
    """Convert degrees, minutes, seconds GPS tuple into signed decimal degrees."""
    try:
        degrees = float(dms_tuple[0])
        minutes = float(dms_tuple[1])
        seconds = float(dms_tuple[2])
        decimal = degrees + (minutes / 60.0) + (seconds / 3600.0)
        if ref.upper() in ["S", "W"]:
            decimal = -decimal
        return round(decimal, 6)
    except Exception as err:
        logger.debug("Failed converting DMS to decimal: %s", err)
        return None


def extract_exif_metadata(image_bytes: bytes) -> dict[str, Any]:
    """Extract EXIF timestamp and GPS coordinates from raw image bytes."""
    meta: dict[str, Any] = {
        "has_gps": False,
        "latitude": None,
        "longitude": None,
        "timestamp": None,
    }
    try:
        pil_img = Image.open(io.BytesIO(image_bytes))
        exif = pil_img.getexif()
        if not exif:
            return meta

        for tag_id, value in exif.items():
            tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
            if tag_name in ["DateTimeOriginal", "DateTime"]:
                meta["timestamp"] = str(value)

        # Parse GPS Info dictionary
        gps_ifd = exif.get_ifd(ExifTags.IFD.GPSInfo)
        if gps_ifd:
            gps_tags = {}
            for t_id, val in gps_ifd.items():
                t_name = ExifTags.GPSTAGS.get(t_id, str(t_id))
                gps_tags[t_name] = val

            lat_dms = gps_tags.get("GPSLatitude")
            lat_ref = gps_tags.get("GPSLatitudeRef", "N")
            lon_dms = gps_tags.get("GPSLongitude")
            lon_ref = gps_tags.get("GPSLongitudeRef", "E")

            if lat_dms and lon_dms:
                lat = _convert_dms_to_decimal(lat_dms, lat_ref)
                lon = _convert_dms_to_decimal(lon_dms, lon_ref)
                if lat is not None and lon is not None:
                    meta["has_gps"] = True
                    meta["latitude"] = lat
                    meta["longitude"] = lon
    except Exception as exc:
        logger.debug("EXIF parsing skipped: %s", exc)

    return meta


def assess_image_quality(
    image_bytes: bytes,
    category: str | None = None,
) -> ImageQualityAssessment:
    """Analyze image using OpenCV Laplacian variance, histogram luminance, and EXIF tags."""
    if not image_bytes:
        return ImageQualityAssessment(
            is_valid=False,
            width=0,
            height=0,
            blur_score=0.0,
            is_blurry=True,
            mean_brightness=0.0,
            is_low_light=True,
            is_overexposed=False,
            has_exif_gps=False,
            gps_latitude=None,
            gps_longitude=None,
            exif_timestamp=None,
            quality_verdict="INVALID_EMPTY",
            citizen_guidance_hi="अपलोड की गई फ़ाइल खाली या अमान्य है।",
            citizen_guidance_en="Uploaded image is empty or invalid.",
        )

    # Decode image from buffer using OpenCV
    np_arr = np.frombuffer(image_bytes, np.uint8)
    img_bgr = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    if img_bgr is None:
        return ImageQualityAssessment(
            is_valid=False,
            width=0,
            height=0,
            blur_score=0.0,
            is_blurry=True,
            mean_brightness=0.0,
            is_low_light=False,
            is_overexposed=False,
            has_exif_gps=False,
            gps_latitude=None,
            gps_longitude=None,
            exif_timestamp=None,
            quality_verdict="INVALID_FORMAT",
            citizen_guidance_hi="छवि प्रारूप असमर्थित है। कृपया JPG या PNG फ़ोटो अपलोड करें।",
            citizen_guidance_en="Unsupported image format. Please upload a standard JPG or PNG.",
        )

    height, width = img_bgr.shape[:2]

    # Convert to grayscale for variance and brightness evaluation
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)

    # 1. Mean Brightness (Luminance) & Contrast
    mean_brightness = float(np.mean(gray))
    brightness_std = float(np.std(gray))
    is_low_light = mean_brightness < LOW_LIGHT_THRESHOLD
    is_overexposed = mean_brightness > OVEREXPOSED_THRESHOLD

    is_street_lighting = category == "street_lighting"
    if is_street_lighting and is_low_light:
        # Night-time street lighting complaints are legitimately dark; only reject
        # pitch-black / lens-covered frames lacking meaningful dynamic range.
        reject_too_dark = (
            mean_brightness < STREET_LIGHTING_LOW_LIGHT_THRESHOLD
            and brightness_std < STREET_LIGHTING_MIN_CONTRAST
        )
        sharpness_gray = _enhance_low_light_gray(gray)
        blur_threshold = STREET_LIGHTING_LOW_LIGHT_BLUR_THRESHOLD
    else:
        reject_too_dark = is_low_light
        sharpness_gray = gray
        blur_threshold = BLUR_THRESHOLD

    # 2. Laplacian Variance (Focus & Blur metric)
    laplacian_var = float(cv2.Laplacian(sharpness_gray, cv2.CV_64F).var())
    is_blurry = laplacian_var < blur_threshold

    # 3. EXIF Metadata extraction
    exif_meta = extract_exif_metadata(image_bytes)

    # 4. Formulate Verdict & Guidance
    if is_blurry:
        verdict = "BLURRY"
        guidance_hi = (
            "फ़ोटो काफी धुंधली है। कृपया कैमरा स्थिर रखकर समस्या स्थल की स्पष्ट तस्वीर लें।"
        )
        guidance_en = (
            "The photo is out of focus or motion-blurred. Please hold your camera steady and retake."
        )
        is_valid = False
    elif reject_too_dark:
        verdict = "TOO_DARK"
        guidance_hi = (
            "तस्वीर में बहुत अंधेरा है। कृपया पर्याप्त रोशनी या टॉर्च ऑन करके फ़ोटो लें।"
        )
        guidance_en = (
            "The photo is severely underexposed. Please retake with adequate lighting or a flash."
        )
        is_valid = False
    elif is_overexposed:
        verdict = "OVEREXPOSED"
        guidance_hi = (
            "फ़ोटो में अत्यधिक प्रकाश (धूप/चमक) है जिससे विवरण स्पष्ट नहीं है। कृपया कोण बदलकर पुनः प्रयास करें।"
        )
        guidance_en = (
            "The photo is washed out due to excessive glare or direct light. Please adjust your angle."
        )
        is_valid = False
    elif width < MIN_DIMENSION or height < MIN_DIMENSION:
        verdict = "LOW_RESOLUTION"
        guidance_hi = "फ़ोटो का रिज़ॉल्यूशन बहुत कम है। कृपया उच्च गुणवत्ता की तस्वीर अपलोड करें।"
        guidance_en = "Image resolution is too low. Please upload a higher resolution photo."
        is_valid = False
    else:
        verdict = "EXCELLENT" if laplacian_var > 200.0 else "ACCEPTABLE"
        guidance_hi = "तस्वीर स्पष्ट और जांच हेतु मान्य है।"
        guidance_en = "Image is sharp and valid for civic inspection."
        is_valid = True

    return ImageQualityAssessment(
        is_valid=is_valid,
        width=width,
        height=height,
        blur_score=round(laplacian_var, 2),
        is_blurry=is_blurry,
        mean_brightness=round(mean_brightness, 2),
        is_low_light=is_low_light,
        is_overexposed=is_overexposed,
        has_exif_gps=exif_meta["has_gps"],
        gps_latitude=exif_meta["latitude"],
        gps_longitude=exif_meta["longitude"],
        exif_timestamp=exif_meta["timestamp"],
        quality_verdict=verdict,
        citizen_guidance_hi=guidance_hi,
        citizen_guidance_en=guidance_en,
    )


def verify_civic_defect(
    image_bytes: bytes,
    category: str | None = None,
) -> CivicDefectVerification:
    """Analyze photographic evidence for civic defect visual patterns."""
    if not image_bytes:
        return CivicDefectVerification(
            category=category,
            defect_detected=False,
            confidence_score=0.0,
            detected_category=None,
            verification_verdict="INVALID_IMAGE",
            visual_features={},
            explanation_hi="अपलोड की गई फ़ाइल खाली या अमान्य है।",
            explanation_en="Uploaded image is empty or invalid.",
        )

    np_arr = np.frombuffer(image_bytes, np.uint8)
    img_bgr = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if img_bgr is None:
        return CivicDefectVerification(
            category=category,
            defect_detected=False,
            confidence_score=0.0,
            detected_category=None,
            verification_verdict="INVALID_FORMAT",
            visual_features={},
            explanation_hi="छवि प्रारूप असमर्थित है।",
            explanation_en="Unsupported image format.",
        )

    h, w = img_bgr.shape[:2]
    # Resize to canonical processing size for fast, consistent computation
    scale = min(1.0, 400.0 / max(h, w))
    if scale < 1.0:
        proc_img = cv2.resize(
            img_bgr,
            (int(w * scale), int(h * scale)),
            interpolation=cv2.INTER_AREA,
        )
    else:
        proc_img = img_bgr

    ph, pw = proc_img.shape[:2]
    total_px = ph * pw

    gray = cv2.cvtColor(proc_img, cv2.COLOR_BGR2GRAY)
    if category == "street_lighting" and float(np.mean(gray)) < LOW_LIGHT_THRESHOLD:
        gray = _enhance_low_light_gray(gray)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)

    # 1. Edge & Contour extraction
    edges = cv2.Canny(blurred, 40, 130)
    edge_density = float(np.count_nonzero(edges) / total_px)

    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    sig_contours = [c for c in contours if cv2.contourArea(c) > 15]
    contour_count = len(sig_contours)

    # 2. Vertical Structure detection (Poles / Posts)
    sobel_x = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
    sobel_y = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
    mean_gx = float(np.mean(np.abs(sobel_x)))
    mean_gy = float(np.mean(np.abs(sobel_y))) + 1e-6
    vertical_ratio = float(mean_gx / mean_gy)

    lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=35, minLineLength=25, maxLineGap=10)
    vertical_lines = 0
    if lines is not None:
        for line in lines:
            pts = line.ravel()
            if len(pts) >= 4:
                x1, y1, x2, y2 = int(pts[0]), int(pts[1]), int(pts[2]), int(pts[3])
                dx = abs(x2 - x1)
                dy = abs(y2 - y1)
                if dy > 1.8 * dx:
                    vertical_lines += 1

    # 3. HSV Color Space Analysis (Asphalt, Chromatic Entropy, Skin detection)
    hsv = cv2.cvtColor(proc_img, cv2.COLOR_BGR2HSV)
    h_ch, s_ch, v_ch = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]

    # Asphalt / Pavement: Neutral saturation, low/mid luminance
    asphalt_mask = (s_ch < 60) & (v_ch >= 30) & (v_ch <= 185)
    asphalt_ratio = float(np.count_nonzero(asphalt_mask) / total_px)

    # Chromatic diversity (Garbage / Debris)
    colored_pixels = s_ch > 35
    if np.count_nonzero(colored_pixels) > (0.04 * total_px):
        color_diversity = float(min(1.0, float(np.std(h_ch[colored_pixels])) / 45.0))
    else:
        color_diversity = 0.05

    # Human skin detection (Anti-selfie / portrait filter)
    skin_mask = (h_ch >= 0) & (h_ch <= 25) & (s_ch >= 40) & (s_ch <= 180) & (v_ch >= 60)
    skin_ratio = float(np.count_nonzero(skin_mask) / total_px)

    visual_features = {
        "edge_density": round(edge_density, 4),
        "contour_count": contour_count,
        "vertical_ratio": round(vertical_ratio, 2),
        "vertical_lines": vertical_lines,
        "asphalt_ratio": round(asphalt_ratio, 3),
        "color_diversity": round(color_diversity, 3),
        "skin_ratio": round(skin_ratio, 3),
    }

    # Anti-Selfie / Irrelevant Scene Check
    if skin_ratio > 0.45:
        return CivicDefectVerification(
            category=category,
            defect_detected=False,
            confidence_score=0.15,
            detected_category=None,
            verification_verdict="MISMATCH",
            visual_features=visual_features,
            explanation_hi="तस्वीर में नागरिक समस्या के बजाय व्यक्ति/पोर्ट्रेट दिखाई दे रहा है। कृपया समस्या स्थल की फ़ोटो लें।",
            explanation_en="Photo appears to be a personal portrait rather than civic infrastructure.",
        )

    # Insufficient visual signals check (Uniform wall / blank sheet)
    if edge_density < 0.003 and contour_count < 2:
        return CivicDefectVerification(
            category=category,
            defect_detected=False,
            confidence_score=0.10,
            detected_category=None,
            verification_verdict="INSUFFICIENT_SIGNALS",
            visual_features=visual_features,
            explanation_hi="तस्वीर में कोई ठोस बुनियादी ढांचा या विकृति स्पष्ट नहीं है (समतल/रिक्त पृष्ठभूमि)।",
            explanation_en="Image lacks visible civic infrastructure features (plain or featureless surface).",
        )

    # Category Scoring Models
    # A. Road Defects (Asphalt + Cavities/Contours + Crack Edges)
    s_asphalt = min(1.0, asphalt_ratio / 0.35)
    s_road_contours = min(1.0, contour_count / 3.0)
    s_road_edges = min(1.0, edge_density / 0.015)
    road_conf = round(0.40 * s_asphalt + 0.35 * s_road_contours + 0.25 * s_road_edges, 2)

    # B. Sanitation / Garbage (Chromatic diversity + Debris contours + Edge texture)
    s_garbage_color = min(1.0, color_diversity / 0.40)
    s_garbage_contours = min(1.0, contour_count / 8.0)
    s_garbage_edges = min(1.0, edge_density / 0.02)
    garbage_conf = round(0.40 * s_garbage_color + 0.35 * s_garbage_contours + 0.25 * s_garbage_edges, 2)

    # C. Street Lighting (Vertical edges + Vertical lines + Structural contrast)
    s_vert_ratio = min(1.0, max(0.0, (vertical_ratio - 0.7) / 0.7))
    s_vert_lines = min(1.0, vertical_lines / 1.0)
    s_vert_edges = min(1.0, edge_density / 0.015)
    light_conf = round(0.45 * s_vert_lines + 0.35 * s_vert_ratio + 0.20 * s_vert_edges, 2)

    candidate_scores = {
        "road_defects": road_conf,
        "sanitation_garbage": garbage_conf,
        "street_lighting": light_conf,
    }

    # Best-matching category inferred from visual features
    detected_cat = max(candidate_scores, key=candidate_scores.get)

    target_cat = category
    if target_cat and target_cat in candidate_scores:
        score = candidate_scores[target_cat]
    else:
        target_cat = detected_cat
        score = candidate_scores[detected_cat]

    if score >= 0.55:
        verdict = "VERIFIED"
        detected = True
        pct = int(score * 100)
        expl_hi = f"तस्वीर में {target_cat} संबंधी साक्ष्य सफलतापूर्वक सत्यापित हुए (विश्वसनीयता: {pct}%)।"
        expl_en = f"Visual indicators for {target_cat} verified successfully (Confidence: {pct}%)."
    elif score >= 0.35:
        verdict = "UNCERTAIN"
        detected = True
        pct = int(score * 100)
        expl_hi = f"तस्वीर में संभावित समस्या के संकेत हैं, परंतु विवरण आंशिक हैं (विश्वसनीयता: {pct}%)।"
        expl_en = f"Potential defect detected, but features are partially obscured (Confidence: {pct}%)."
    else:
        verdict = "MISMATCH"
        detected = False
        pct = int(score * 100)
        expl_hi = f"तस्वीर में {target_cat} संबंधी स्पष्ट लक्षण नहीं दिखे (विश्वसनीयता: {pct}%)।"
        expl_en = f"Visual features do not match expected patterns for {target_cat} (Confidence: {pct}%)."

    return CivicDefectVerification(
        category=category,
        defect_detected=detected,
        confidence_score=score,
        detected_category=detected_cat,
        verification_verdict=verdict,
        visual_features=visual_features,
        explanation_hi=expl_hi,
        explanation_en=expl_en,
    )
