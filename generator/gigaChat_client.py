"""
Небольшой клиент для API GigaChat (Сбер).

Что делает:
  * получает access token по OAuth (ключ авторизации берётся из переменной
    окружения GIGACHAT_CREDENTIALS или из файла .env, в репозиторий ключ не попадает);
  * отправляет запросы в chat/completions с повторами при 429/5xx;
  * умеет вытаскивать JSON из ответа модели (она любит оборачивать его в ```).

Сертификат: для API нужен корневой сертификат Минцифры. Путь к нему можно
передать через GIGACHAT_CA_BUNDLE. Если сертификата нет, можно запустить
с GIGACHAT_VERIFY_SSL=false (только для учебных целей).
"""
import json
import os
import re
import time
import uuid
from pathlib import Path

import requests

OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
CHAT_URL = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"


class GigaChatError(RuntimeError):
    pass


def load_dotenv(path=".env"):
    """Очень простой разбор .env (KEY=VALUE), существующие переменные не трогаем."""
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class GigaChatClient:
    def __init__(self, credentials=None, scope="GIGACHAT_API_PERS", model="GigaChat",
                 timeout=90, min_interval=1.0):
        load_dotenv()
        self.credentials = credentials or os.environ.get("GIGACHAT_CREDENTIALS")
        if not self.credentials:
            raise GigaChatError(
                "Не задан ключ авторизации. Установите переменную окружения "
                "GIGACHAT_CREDENTIALS (или создайте файл .env по образцу .env.example)."
            )
        self.scope = os.environ.get("GIGACHAT_SCOPE", scope)
        self.model = os.environ.get("GIGACHAT_MODEL", model)
        self.timeout = timeout
        self.min_interval = min_interval
        self._token = None
        self._token_exp = 0.0
        self._last_call = 0.0
        self.usage = {"requests": 0, "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

        ca = os.environ.get("GIGACHAT_CA_BUNDLE")
        if os.environ.get("GIGACHAT_VERIFY_SSL", "true").lower() == "false":
            self.verify = False
            requests.packages.urllib3.disable_warnings()
        else:
            self.verify = ca if ca else True

    # --- авторизация -----------------------------------------------------
    def _ensure_token(self, force=False):
        if not force and self._token and time.time() < self._token_exp - 60:
            return
        headers = {
            "Authorization": f"Basic {self.credentials}",
            "RqUID": str(uuid.uuid4()),
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        }
        r = requests.post(OAUTH_URL, headers=headers, data={"scope": self.scope},
                          timeout=self.timeout, verify=self.verify)
        if r.status_code != 200:
            raise GigaChatError(f"OAuth: {r.status_code} {r.text[:200]}")
        data = r.json()
        self._token = data["access_token"]
        # expires_at приходит в миллисекундах
        self._token_exp = data.get("expires_at", (time.time() + 1500) * 1000) / 1000.0

    # --- запросы ---------------------------------------------------------
    def chat(self, messages, temperature=0.9, max_tokens=2048, retries=4):
        last_err = None
        for attempt in range(retries):
            wait = self.min_interval - (time.time() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            try:
                self._ensure_token()
                r = requests.post(
                    CHAT_URL,
                    headers={"Authorization": f"Bearer {self._token}",
                             "Content-Type": "application/json"},
                    json={"model": self.model, "messages": messages,
                          "temperature": temperature, "max_tokens": max_tokens},
                    timeout=self.timeout, verify=self.verify,
                )
                self._last_call = time.time()
            except requests.RequestException as e:
                last_err = e
                time.sleep(2 ** attempt)
                continue
            if r.status_code == 401:
                self._ensure_token(force=True)
                continue
            if r.status_code in (429, 500, 502, 503, 504):
                last_err = GigaChatError(f"HTTP {r.status_code}")
                time.sleep(3 * (attempt + 1))
                continue
            if r.status_code != 200:
                raise GigaChatError(f"chat: {r.status_code} {r.text[:300]}")
            data = r.json()
            u = data.get("usage") or {}
            self.usage["requests"] += 1
            for k in ("prompt_tokens", "completion_tokens", "total_tokens"):
                self.usage[k] += int(u.get(k, 0))
            return data["choices"][0]["message"]["content"]
        raise GigaChatError(f"Не удалось получить ответ после {retries} попыток: {last_err}")

    def ask_json(self, system, user, temperature=0.9, max_tokens=2048, attempts=3):
        """Просит модель вернуть JSON и разбирает ответ. При неудаче повторяет запрос."""
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        for _ in range(attempts):
            text = self.chat(msgs, temperature=temperature, max_tokens=max_tokens)
            try:
                return extract_json(text)
            except ValueError:
                continue
        raise GigaChatError("Модель не вернула корректный JSON")


def extract_json(text):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    for open_ch, close_ch in (("[", "]"), ("{", "}")):
        i, j = text.find(open_ch), text.rfind(close_ch)
        if i != -1 and j > i:
            try:
                return json.loads(text[i:j + 1])
            except json.JSONDecodeError:
                pass
    raise ValueError("JSON не найден")
