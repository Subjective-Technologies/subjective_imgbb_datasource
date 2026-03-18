import os
import base64
import requests
from typing import Any, Dict, Optional
from subjective_abstract_data_source_package import SubjectiveDataSource
from brainboost_data_source_logger_package.BBLogger import BBLogger

IMGBB_UPLOAD_URL = "https://api.imgbb.com/1/upload"


class SubjectiveImgbbDataSource(SubjectiveDataSource):
    """
    Datasource that uploads images to imgbb.

    Configure the connection with your imgbb API key, then send requests with
    an image path. Each request returns the uploaded image URLs and metadata.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        conn = getattr(self, "_connection", {}) or {}
        params = self.params if isinstance(self.params, dict) else {}
        self.api_key = conn.get("api_key") or params.get("api_key")

    @classmethod
    def connection_schema(cls):
        return {
            "api_key": {
                "type": "password",
                "label": "ImgBB API Key",
                "description": "API key from https://api.imgbb.com.",
                "required": True,
            },
        }

    @classmethod
    def request_schema(cls):
        return {
            "path": {
                "type": "file_path",
                "label": "Image Path",
                "description": "Local image file to upload.",
                "required": True,
            },
        }

    @classmethod
    def output_schema(cls):
        return {
            "url": {"type": "url", "label": "URL"},
            "display_url": {"type": "url", "label": "Display URL"},
            "url_viewer": {"type": "url", "label": "Viewer URL"},
            "delete_url": {"type": "url", "label": "Delete URL"},
            "id": {"type": "text", "label": "Image ID"},
            "title": {"type": "text", "label": "Title"},
            "size": {"type": "number", "label": "Size"},
            "source_path": {"type": "file_path", "label": "Source Path"},
            "error": {"type": "text", "label": "Error"},
        }

    @classmethod
    def icon(cls) -> str:
        icon_path = os.path.join(os.path.dirname(__file__), "icon.svg")
        try:
            with open(icon_path, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            BBLogger.log(f"Error reading icon file: {e}")
            return ""

    def supports_chat(self) -> bool:
        return True

    def handle_message(self, message, files=None):
        if files:
            BBLogger.log("[SubjectiveImgbbDataSource] Attached files are ignored; expecting a local image path.")
        return self._handle_upload_request(message)

    def run(self, request):
        return self.handle_message(request)

    def _handle_upload_request(self, message: Any) -> Dict[str, Any]:
        image_path = self._extract_image_path(message)

        if not self.api_key:
            return {"error": "imgbb API key is required. Get one at https://api.imgbb.com"}

        if not image_path or not str(image_path).strip():
            return {"error": "Image path is required. Send a path string or {\"image_path\": \"...\"}"}

        path = str(image_path).strip()
        if not os.path.isfile(path):
            return {"error": f"Image file not found: {path}"}

        try:
            with open(path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            payload = {
                "key": self.api_key,
                "image": image_data,
                "name": os.path.basename(path),
            }
            response = requests.post(IMGBB_UPLOAD_URL, data=payload, timeout=30)
            response.raise_for_status()

            data = response.json()
            if not data.get("success"):
                error_msg = data.get("error", {}).get("message", str(data))
                return {"error": f"imgbb upload failed: {error_msg}"}

            img_data = data.get("data", {})
            result = {
                "url": img_data.get("url"),
                "display_url": img_data.get("display_url"),
                "url_viewer": img_data.get("url_viewer"),
                "delete_url": img_data.get("delete_url"),
                "id": img_data.get("id"),
                "title": img_data.get("title"),
                "size": img_data.get("size"),
                "source_path": path,
            }
            BBLogger.log(f"[SubjectiveImgbbDataSource] Uploaded image to {result.get('url')}")
            return result

        except requests.RequestException as e:
            BBLogger.log(f"[SubjectiveImgbbDataSource] Request error: {e}")
            return {"error": f"Failed to upload to imgbb: {e}"}

    def _extract_image_path(self, message: Any) -> Optional[str]:
        """Extract image path from message (string or dict)."""
        if isinstance(message, str):
            return message.strip() or None
        if isinstance(message, dict):
            for key in ("image_path", "image_file", "file_path", "path", "message", "content", "text"):
                val = message.get(key)
                if val and str(val).strip():
                    return str(val).strip()
        return None
