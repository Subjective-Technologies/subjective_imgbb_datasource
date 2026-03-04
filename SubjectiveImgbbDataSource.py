import os
import base64
import requests
from typing import Dict, Any
from subjective_abstract_data_source_package import SubjectiveOnDemandDataSource
from brainboost_data_source_logger_package.BBLogger import BBLogger

IMGBB_UPLOAD_URL = "https://api.imgbb.com/1/upload"


class SubjectiveImgbbDataSource(SubjectiveOnDemandDataSource):
    """
    On-demand data source that uploads images to imgbb.

    Set up the connection with your imgbb API key, then send messages with the
    image path. Each message receives the uploaded image URL as the response.

    Message format (via Redis ondemand_chat_request_{pid}):
    - String: "C:/path/to/image.png"  (path used directly)
    - Dict: {"image_path": "C:/path/to/image.png"} or {"image_file": "..."}

    Response: {"url": "https://i.ibb.co/...", "display_url": "...", ...}
    """

    def _process_message(self, message: Any) -> Dict[str, Any]:
        """
        Process a message containing an image path: upload to imgbb and return the URL.
        """
        image_path = self._extract_image_path(message)
        api_key = self.params.get("api_key")

        if not api_key:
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
                "key": api_key,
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

    def _extract_image_path(self, message: Any) -> str | None:
        """Extract image path from message (string or dict)."""
        if isinstance(message, str):
            return message.strip() or None
        if isinstance(message, dict):
            for key in ("image_path", "image_file", "file_path", "path"):
                val = message.get(key)
                if val and str(val).strip():
                    return str(val).strip()
        return None

    def get_icon(self) -> str:
        icon_path = os.path.join(os.path.dirname(__file__), "icon.svg")
        try:
            with open(icon_path, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            BBLogger.log(f"Error reading icon file: {e}")
            return ""

    def get_connection_data(self) -> dict:
        return {
            "connection_type": "Custom",
            "fields": [
                "connection_name",
                "api_key",  # imgbb API key - triggers password field (contains "key")
            ],
        }
