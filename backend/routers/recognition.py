from fastapi import APIRouter, File, HTTPException, UploadFile, status
from typing import Annotated

from schemas import ResistorScanResponse
from services import decode_resistor_image

router = APIRouter(prefix="/recognition", tags=["Computer Vision"])

ALLOWED_IMAGE_TYPES = ["image/jpeg", "image/jpg", "image/png", "image/webp"]
MAX_IMAGE_SIZE = 10500000 #almost 10MB

@router.post("/scan-resistor", response_model=ResistorScanResponse)
def scan_resistor(
    image: Annotated[UploadFile, File(description="Photo of a resistor")]
):
    if image.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{image.content_type}'. Upload a JPEG, PNG, or WEBP image."
        )

    if image.size is not None and image.size > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Uploaded image size is {image.size / 1_000_000:.2f} MB, which exceeds the maximum size of 10MB."
        )

    image_bytes = image.file.read(MAX_IMAGE_SIZE + 1)
    if not image_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty. Please provide a valid image."
        )
    if len(image_bytes) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Uploaded image size exceeds the maximum size of 10MB."
        )

    result = decode_resistor_image(image_bytes, filename=image.filename)
    return ResistorScanResponse(**result)