"""Computer Vision service for image quality, blur, and EXIF assessment."""

import io
import logging
from typing import Any

import cv2
import numpy as np
from PIL import ExifTags, Image

from app.modules.vision.schemas import ImageQualityAssessment

logger = logging.getLogger(__name__)

BLUR_THRESHOLD = 95.0
LOW_LIGHT_THRESHOLD = 35.0
OVEREXPOSED_THRESHOLD = 235.0
MIN_DIMENSION = 200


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


def assess_image_quality(image_bytes: bytes) -> ImageQualityAssessment:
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

    # 1. Laplacian Variance (Focus & Blur metric)
    laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    is_blurry = laplacian_var < BLUR_THRESHOLD

    # 2. Mean Brightness (Luminance)
    mean_brightness = float(np.mean(gray))
    is_low_light = mean_brightness < LOW_LIGHT_THRESHOLD
    is_overexposed = mean_brightness > OVEREXPOSED_THRESHOLD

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
    elif is_low_light:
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
