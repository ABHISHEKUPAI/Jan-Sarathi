"""Schemas for computer vision evidence quality analysis."""

from pydantic import BaseModel, Field


class ImageQualityAssessment(BaseModel):
    """Quality metrics and integrity checks for civic evidence photographs."""

    is_valid: bool = Field(
        ..., description="True if image meets minimum quality standards for government submission"
    )
    width: int = Field(..., description="Image width in pixels")
    height: int = Field(..., description="Image height in pixels")
    blur_score: float = Field(
        ..., description="Laplacian variance score. Scores below 100 indicate noticeable blur/shake"
    )
    is_blurry: bool = Field(..., description="True if blur_score is below acceptable threshold")
    mean_brightness: float = Field(
        ..., description="Average grayscale luminance (0 to 255)"
    )
    is_low_light: bool = Field(
        ..., description="True if photo is underexposed or taken in severe darkness (< 40.0)"
    )
    is_overexposed: bool = Field(
        ..., description="True if photo is washed out or overexposed (> 235.0)"
    )
    has_exif_gps: bool = Field(
        default=False, description="True if photo contains embedded EXIF GPS coordinates"
    )
    gps_latitude: float | None = Field(
        default=None, description="Extracted GPS Latitude in decimal degrees"
    )
    gps_longitude: float | None = Field(
        default=None, description="Extracted GPS Longitude in decimal degrees"
    )
    exif_timestamp: str | None = Field(
        default=None, description="Timestamp recorded by camera hardware"
    )
    quality_verdict: str = Field(
        ..., description="Verdict: 'EXCELLENT', 'ACCEPTABLE', 'BLURRY', 'TOO_DARK', 'OVEREXPOSED'"
    )
    citizen_guidance_hi: str = Field(
        ..., description="Actionable guidance in Hindi for the citizen"
    )
    citizen_guidance_en: str = Field(
        ..., description="Actionable guidance in English for the citizen"
    )


class CivicDefectVerification(BaseModel):
    """Computer Vision assessment of civic defect visual indicators."""

    category: str | None = Field(
        default=None,
        description="Target grievance category (e.g. street_lighting, road_defects, sanitation_garbage)",
    )
    defect_detected: bool = Field(
        ...,
        description="True if evidence exhibits characteristic visual patterns of the claimed civic defect",
    )
    confidence_score: float = Field(
        ..., description="Defect confidence score between 0.0 and 1.0"
    )
    detected_category: str | None = Field(
        default=None, description="Category inferred purely from image features"
    )
    verification_verdict: str = Field(
        ...,
        description="Verdict: 'VERIFIED', 'UNCERTAIN', 'MISMATCH', 'INSUFFICIENT_SIGNALS'",
    )
    visual_features: dict[str, float | int] = Field(
        default_factory=dict,
        description="Extracted edge, contour, and chromatic distribution metrics",
    )
    explanation_hi: str = Field(
        ..., description="Explanation in Hindi regarding defect verification"
    )
    explanation_en: str = Field(
        ..., description="Explanation in English regarding defect verification"
    )
