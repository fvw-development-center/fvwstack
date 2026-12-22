"""Sends the owner a Telegram message from the publishing step, once. Needs TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID."""
import http.client
import json
import os
import re
import sys
from pathlib import Path
from urllib import error, request
from uuid import uuid4


class TelegramRejected(ValueError):
    def __init__(self, problem, code=None):
        super().__init__(problem)
        self.code = code


def call(method, fields, attachment=None):
    token, chat = os.environ.get('TELEGRAM_BOT_TOKEN', ''), os.environ.get('TELEGRAM_CHAT_ID', '')
    if not re.fullmatch(r'\d+:[A-Za-z0-9_-]+', token) or not re.fullmatch(r'-?\d+|@[A-Za-z0-9_]+', chat):
        raise TelegramRejected('configure TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID')
    fields = {'chat_id': chat, **fields}
    boundary = uuid4().hex
    payload = ''.join(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
                      for name, value in fields.items()).encode()
    if attachment:
        name, filename, body = attachment
        payload += (f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
                    'Content-Type: text/markdown; charset=utf-8\r\n\r\n').encode() + body + b'\r\n'
    payload += f'--{boundary}--\r\n'.encode()
    req = request.Request(f'https://api.telegram.org/bot{token}/{method}', data=payload,
                          headers={'Content-Type': f'multipart/form-data; boundary={boundary}'})
    try:
        with request.urlopen(req, timeout=30) as response:
            result = json.load(response)
        message = result.get('result', {}).get('message_id')
        if result.get('ok') is not True or type(message) is not int:
            raise ValueError
        return message
    except error.HTTPError as exc:
        problem = f'Telegram returned HTTP {exc.code}; check the bot token, chat ID, and bot access'
        if 400 <= exc.code < 500 and exc.code != 408:
            raise TelegramRejected(problem, exc.code) from None
        raise ValueError(problem) from None
    except (OSError, http.client.HTTPException, ValueError, AttributeError):
        raise ValueError('Telegram did not confirm delivery') from None


def send(text, html=None, file=None):
    """Send plain text, or a rich message (Telegram's HTML) with an optional (filename, bytes) attached.

    If Telegram refuses the rich message, the text and the file still go out plainly. Returns the message ID."""
    if html:
        rich = {'html': html, 'skip_entity_detection': True}
        if file:
            rich['html'] += '<tg-document src="tg://document?id=file"></tg-document>'
            rich['media'] = [{'id': 'file', 'media': {'type': 'document', 'media': 'attach://file'}}]
        try:
            return call('sendRichMessage', {'rich_message': json.dumps(rich)}, ('file', *file) if file else None)
        except TelegramRejected as exc:
            if exc.code not in (400, 404):
                raise
            # A rejected message was not sent, so sending another cannot repeat it.
            print('Telegram rejected the rich message; sending it plainly', file=sys.stderr)
    if file:
        return call('sendDocument', {'caption': text[:1024]}, ('document', *file))
    return call('sendMessage', {'text': text[:4096]})


def once(key, deliver, folder='/state/telegram'):
    """Run deliver() at most once per key, also across restarts. Returns the message ID.

    If a send was started and never confirmed, stop: only the owner can see whether it arrived."""
    sent, pending = Path(folder) / f'{key}.sent', Path(folder) / f'{key}.pending'
    sent.parent.mkdir(parents=True, exist_ok=True)
    if sent.exists():
        return int(sent.read_text())
    try:
        pending.open('x').close()
    except FileExistsError:
        raise ValueError(f'An earlier send of {key} is unconfirmed. Look at the chat, then delete {pending} to send it '
                         'again, or rename it to .sent with the message ID inside') from None
    try:
        message = deliver()
    except TelegramRejected:
        pending.unlink()
        raise
    pending.write_text(str(message))
    pending.replace(sent)
    return message
