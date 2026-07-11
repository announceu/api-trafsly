# -*- coding: utf-8 -*-
# хат фууу анонси клааассс
import json
import requests
import asyncio
from typing import Dict, Any, Optional, List
import logging

logger = logging.getLogger(__name__)

class TrafslyAPI:
    def __init__(self, api_key: str, api_url: str = "https://api.trafsly.com"):
        self.api_key = api_key
        self.api_url = api_url
        self.headers = {
            "Auth": self.api_key,
            "Content-Type": "application/json"
        }
        self.debug_mode = False

    def _format_debug_payload(self, payload: Any) -> str:
        if payload is None:
            return "null"
        try:
            return json.dumps(payload, ensure_ascii=False)
        except Exception:
            return str(payload)

    def _mask_headers(self, headers: Dict[str, Any]) -> Dict[str, Any]:
        masked = {}
        for key, value in headers.items():
            if isinstance(value, str) and key.lower() == "auth":
                masked[key] = "***"
            else:
                masked[key] = value
        return masked

    def _request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        try:
            url = f"{self.api_url}{endpoint}"
            kwargs['headers'] = self.headers
            kwargs['timeout'] = kwargs.get('timeout', 10)

            if self.debug_mode:
                logger.info(f"Trafsly API DEBUG request: {method} {url} | headers={self._mask_headers(self.headers)} | params={self._format_debug_payload(kwargs.get('params'))} | json={self._format_debug_payload(kwargs.get('json'))} | data={self._format_debug_payload(kwargs.get('data'))}")
            response = requests.request(method, url, **kwargs)
            if self.debug_mode:
                body = response.text
                if len(body) > 1200:
                    body = body[:1200] + '...'
                logger.info(f"Trafsly API DEBUG response: {response.status_code} {response.reason} | body={body}")
            response.raise_for_status()
            try:
                return response.json()
            except ValueError as e:
                if self.debug_mode:
                    logger.info(f"Trafsly API DEBUG JSON parse error: {e} | body={response.text[:1000]}")
                logger.error(f"Trafsly API JSON ошибка: {e}")
                return {"status": "error", "detail": "invalid JSON response", "body": response.text[:1000]}
        except requests.exceptions.RequestException as e:
            if self.debug_mode:
                logger.info(f"Trafsly API DEBUG error: {method} {url} | error={e}")
            logger.error(f"Trafsly API ошибка: {e}")
            return {"status": "error", "detail": str(e)}
    
    async def get_sponsors(
        self,
        user_id: int,
        chat_id: Optional[int] = None,
        first_name: Optional[str] = None,
        username: Optional[str] = None,
        language_code: str = "ru",
        is_premium: bool = False,
        max_sponsors: int = 5,
        action: str = "subscribe"
    ) -> Dict[str, Any]:
        payload = {
            "user_id": user_id,
            "language_code": language_code,
            "is_premium": is_premium,
            "max_sponsors": max_sponsors,
            "action": action
        }
        if chat_id:
            payload["chat_id"] = chat_id
        if first_name:
            payload["first_name"] = first_name
        if username:
            payload["username"] = username
        return self._request("POST", "/api/v1/get-sponsors", json=payload)
    
    async def confirm_subscription(self, user_id: int, ads_id: int) -> Dict[str, Any]:
        payload = {
            "user_id": user_id,
            "ads_id": ads_id
        }
        return self._request("POST", "/api/v1/confirm-subscription", json=payload)
    
    async def get_balance(self) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/get-balance")
    
    async def get_statistics(
        self,
        action: str = "allbots",
        bot_id: Optional[int] = None,
        output_format: str = "json"
    ) -> Dict[str, Any]:
        params = {
            "api_token": self.api_key,
            "action": action,
            "output_format": output_format
        }
        if bot_id:
            params["bot_id"] = bot_id
        return self._request("GET", "/api/v1/statistic", params=params)
    
    async def health_check(self) -> bool:
        url = f"{self.api_url}/api/v1/health"
        try:
            if self.debug_mode:
                logger.info(f"Trafsly API DEBUG health_check GET {url}")
            response = requests.get(url, timeout=5)
            if self.debug_mode:
                body = response.text
                if len(body) > 1200:
                    body = body[:1200] + '...'
                logger.info(f"Trafsly API DEBUG health_check response: {response.status_code} {response.reason} | body={body}")
            return response.json().get("status") == "ok"
        except Exception as e:
            if self.debug_mode:
                logger.info(f"Trafsly API DEBUG health_check error: {e}")
            logger.error(f"Trafsly health check ошибка: {e}")
            return False
    
    async def check(
        self,
        user_id: int,
        language_code: str = "ru",
        first_name: Optional[str] = None,
        username: Optional[str] = None
    ) -> bool:
        try:
            result = await self.get_sponsors(
                user_id=user_id,
                language_code=language_code,
                first_name=first_name,
                username=username,
                max_sponsors=1
            )
            if self.debug_mode:
                status = result.get("status")
                sponsors = result.get("sponsors", [])
                detail = result.get("detail", "")
                logger.info(f"Trafsly API DEBUG check result: status={status} sponsors_count={len(sponsors)} detail={detail}")
                if status == "ok":
                    logger.info("Trafsly API DEBUG: нет задач, подписка не требуется")
                elif status == "warning" and not sponsors:
                    logger.info("Trafsly API DEBUG: статус warning, но список задач пуст")
                elif status == "warning":
                    logger.info("Trafsly API DEBUG: есть задачи, требуется выполнить подписки")
            return result.get("status") == "ok"
        except Exception as e:
            logger.error(f"Trafsly check ошибка: {e}")
            return False
    
    async def get_instructions(
        self,
        user_id: int,
        language_code: str = "ru"
    ) -> str:
        try:
            result = await self.get_sponsors(
                user_id=user_id,
                language_code=language_code,
                max_sponsors=10
            )
            
            if result.get("status") != "warning":
                if self.debug_mode:
                    logger.info("Trafsly API DEBUG get_instructions: нет обязательных заданий")
                return "✅ Вы выполнили все задания!"
            sponsors = result.get("sponsors", [])
            if not sponsors:
                if self.debug_mode:
                    logger.info("Trafsly API DEBUG get_instructions: статус warning, но список задач пуст")
                return "✅ Вы выполнили все задания!"
            message = "📋 <b>Выполните задания для продолжения:</b>\n\n"
            for sponsor in sponsors:
                title = sponsor.get("title", "Задание")
                resource_type = sponsor.get("resource_type", "channel")
                
                if resource_type == "channel":
                    message += f"👤 Подпишитесь на канал: <b>{title}</b>\n"
                elif resource_type == "bot":
                    message += f"🤖 Запустите бота: <b>{title}</b>\n"
                else:
                    message += f"📌 Выполните: <b>{title}</b>\n"
            message += "\n💡 После выполнения задания нажмите кнопку ниже."
            return message
        except Exception as e:
            logger.error(f"Trafsly get_instructions ошибка: {e}")
            return "❌ Ошибка при получении инструкций"

def run_async(coro):
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    if loop.is_running():
        import concurrent.futures
        future = asyncio.ensure_future(coro, loop=loop)
        return future.result(timeout=10)
    else:
        return loop.run_until_complete(coro)
