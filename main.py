# -*- coding: utf-8 -*-
"""
IPTV CHECKER PRO - Pydroid 3
Vérification d'un compte Xtream ou d'une URL M3U (un compte à la fois).

Dépendances :
    pip install requests
Kivy doit être installé dans Pydroid 3.

Le checker interroge player_api.php pour Xtream ou les identifiants extraits
d'une URL M3U compatible. Une M3U brute est testée directement ; sa date
d'expiration n'est pas déductible si le serveur ne la communique pas.
"""

import threading
import json
from datetime import datetime
from urllib.parse import urlparse, parse_qs

import requests

from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.metrics import dp
from kivy.utils import get_color_from_hex
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget


BG = "#0B1020"
PANEL = "#151E32"
PANEL2 = "#1B2942"
GOLD = "#F4B942"
WHITE = "#F4F7FB"
MUTED = "#9AAAC2"
GREEN = "#35C979"
RED = "#FF5D68"
BLUE = "#4C9AFF"
ORANGE = "#FFAA4C"


def rgba(hex_color):
    return get_color_from_hex(hex_color)


class ResultLine(BoxLayout):
    def __init__(self, caption, value="—", value_color=WHITE, **kwargs):
        super().__init__(orientation="horizontal", size_hint_y=None,
                         height=dp(42), spacing=dp(8), **kwargs)
        self.add_widget(Label(text=caption, color=rgba(MUTED),
                              font_size="13sp", halign="left",
                              valign="middle", size_hint_x=0.43))
        self.value_label = Label(text=value, color=rgba(value_color),
                                 font_size="13sp", bold=True,
                                 halign="right", valign="middle",
                                 size_hint_x=0.57)
        self.value_label.bind(size=self._fit)
        self.add_widget(self.value_label)

    def _fit(self, instance, size):
        instance.text_size = (size[0], None)


class CheckerApp(App):
    def build(self):
        self.title = "IPTV CHECKER PRO"
        self.busy = False

        root = BoxLayout(orientation="vertical", padding=[dp(14), dp(12)],
                         spacing=dp(10))
        root.canvas.before.clear()
        with root.canvas.before:
            from kivy.graphics import Color, Rectangle
            Color(*rgba(BG))
            self.bg_rect = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=self._update_bg, size=self._update_bg)

        header = BoxLayout(orientation="vertical", size_hint_y=None,
                           height=dp(76), spacing=dp(2))
        title = Label(text="[b]IPTV CHECKER [color=F4B942]PRO[/color][/b]",
                      markup=True, font_size="25sp", color=rgba(WHITE),
                      halign="center", valign="middle")
        subtitle = Label(text="XTREAM  •  SINGLE ACCOUNT VERIFIER",
                         font_size="10sp", color=rgba(MUTED))
        header.add_widget(title)
        header.add_widget(subtitle)
        root.add_widget(header)

        scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        content = BoxLayout(orientation="vertical", spacing=dp(11),
                            size_hint_y=None, padding=[0, 0, 0, dp(8)])
        content.bind(minimum_height=content.setter("height"))

        form_card = self.card()
        form_card.add_widget(self.section_title("MODE DE VÉRIFICATION"))
        mode_row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        self.mode = "AUTO"
        self.mode_buttons = {}
        for mode_name in ("XTREAM", "M3U", "AUTO"):
            mode_btn = Button(text=mode_name, bold=True, background_normal="",
                              background_color=rgba(GOLD if mode_name == "AUTO" else PANEL2),
                              color=rgba("#101522" if mode_name == "AUTO" else WHITE))
            mode_btn.bind(on_release=lambda btn, m=mode_name: self.select_mode(m))
            self.mode_buttons[mode_name] = mode_btn
            mode_row.add_widget(mode_btn)
        form_card.add_widget(mode_row)

        form_card.add_widget(self.section_title("IDENTIFIANTS XTREAM"))
        self.host = self.add_field(form_card, "HOST / URL", "http://serveur:8080")
        self.username = self.add_field(form_card, "USERNAME", "Entrez votre username")
        self.password = self.add_field(form_card, "PASSWORD", "Entrez votre password",
                                       password=True)

        form_card.add_widget(self.section_title("URL M3U"))
        m3u_row = BoxLayout(size_hint_y=None, height=dp(82), spacing=dp(6))
        self.m3u_input = TextInput(
            hint_text="Collez ici votre lien M3U complet", multiline=True,
            size_hint_y=1, padding=[dp(10), dp(9)], background_normal="",
            background_active="", background_color=rgba(PANEL2),
            foreground_color=rgba(WHITE), cursor_color=rgba(GOLD),
            hint_text_color=rgba("#71819A"), font_size="12sp")
        m3u_row.add_widget(self.m3u_input)
        m3u_actions = BoxLayout(orientation="vertical", size_hint_x=0.28, spacing=dp(5))
        paste_btn = Button(text="COLLER", bold=True, background_normal="",
                           background_color=rgba(BLUE), color=rgba(WHITE), font_size="11sp")
        paste_btn.bind(on_release=self.paste_m3u)
        copy_m3u_btn = Button(text="COPIER", bold=True, background_normal="",
                              background_color=rgba(PANEL2), color=rgba(WHITE), font_size="11sp")
        copy_m3u_btn.bind(on_release=self.copy_m3u)
        m3u_actions.add_widget(paste_btn)
        m3u_actions.add_widget(copy_m3u_btn)
        m3u_row.add_widget(m3u_actions)
        form_card.add_widget(m3u_row)
        content.add_widget(form_card)

        actions = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(9))
        self.check_btn = Button(text="CHECK ACCOUNT", bold=True,
                                background_normal="", background_color=rgba(GOLD),
                                color=rgba("#101522"), font_size="15sp")
        self.check_btn.bind(on_release=self.start_check)
        clear_btn = Button(text="CLEAR", size_hint_x=0.32,
                           background_normal="", background_color=rgba(PANEL2),
                           color=rgba(WHITE), bold=True)
        clear_btn.bind(on_release=self.clear_all)
        actions.add_widget(self.check_btn)
        actions.add_widget(clear_btn)
        content.add_widget(actions)

        status_card = self.card()
        status_card.add_widget(self.section_title("STATUT DE L'ABONNEMENT"))
        self.status_value = Label(text="EN ATTENTE",
                                  color=rgba(MUTED), bold=True,
                                  font_size="22sp", size_hint_y=None,
                                  height=dp(42))
        status_card.add_widget(self.status_value)
        self.expiry_value = Label(text="Expiration : —",
                                  color=rgba(WHITE), bold=True,
                                  font_size="15sp", size_hint_y=None,
                                  height=dp(32))
        status_card.add_widget(self.expiry_value)
        self.remaining_value = Label(text="Durée restante : —",
                                     color=rgba(MUTED), font_size="13sp",
                                     size_hint_y=None, height=dp(27))
        status_card.add_widget(self.remaining_value)
        content.add_widget(status_card)

        info_card = self.card()
        info_card.add_widget(self.section_title("INFORMATIONS SERVEUR"))
        self.result_rows = {}
        fields = [
            ("username", "Username"),
            ("status", "État du compte"),
            ("created", "Date de création"),
            ("max_connections", "Connexions max."),
            ("active_connections", "Connexions actives"),
            ("server", "Serveur"),
            ("timezone", "Fuseau horaire"),
            ("response", "Temps de réponse"),
            ("playlist", "Playlist M3U"),
            ("channels", "Entrées playlist"),
        ]
        for key, caption in fields:
            line = ResultLine(caption)
            self.result_rows[key] = line.value_label
            info_card.add_widget(line)
        content.add_widget(info_card)

        self.message = Label(text="Saisissez vos identifiants puis appuyez sur CHECK.",
                             color=rgba(MUTED), font_size="12sp",
                             size_hint_y=None, height=dp(42),
                             halign="center", valign="middle")
        content.add_widget(self.message)

        self.copy_btn = Button(text="COPIER LE RAPPORT",
                               size_hint_y=None, height=dp(45),
                               background_normal="",
                               background_color=rgba(BLUE),
                               color=rgba(WHITE), bold=True,
                               disabled=True)
        self.copy_btn.bind(on_release=self.copy_report)
        content.add_widget(self.copy_btn)

        footer = Label(text="IPTV CHECKER PRO  •  Vérification via API Xtream",
                       color=rgba("#64748B"), font_size="10sp",
                       size_hint_y=None, height=dp(25))
        content.add_widget(footer)

        scroll.add_widget(content)
        root.add_widget(scroll)
        return root

    def _update_bg(self, instance, value):
        self.bg_rect.pos = instance.pos
        self.bg_rect.size = instance.size

    def card(self):
        box = BoxLayout(orientation="vertical", padding=dp(13),
                        spacing=dp(7), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        with box.canvas.before:
            from kivy.graphics import Color, RoundedRectangle
            Color(*rgba(PANEL))
            box.bg = RoundedRectangle(pos=box.pos, size=box.size,
                                      radius=[dp(13)])
        box.bind(pos=lambda w, p: setattr(box.bg, "pos", p),
                 size=lambda w, s: setattr(box.bg, "size", s))
        return box

    def section_title(self, text):
        return Label(text=f"[b][color=F4B942]{text}[/color][/b]",
                     markup=True, font_size="12sp",
                     halign="left", size_hint_y=None, height=dp(27))

    def add_field(self, parent, caption, hint, password=False):
        parent.add_widget(Label(text=caption, color=rgba(MUTED),
                                font_size="11sp", bold=True,
                                halign="left", size_hint_y=None,
                                height=dp(20)))
        field = TextInput(hint_text=hint, multiline=False,
                          password=password, size_hint_y=None,
                          height=dp(45), padding=[dp(11), dp(11)],
                          background_normal="", background_active="",
                          background_color=rgba(PANEL2),
                          foreground_color=rgba(WHITE),
                          cursor_color=rgba(GOLD),
                          hint_text_color=rgba("#71819A"),
                          font_size="14sp")
        parent.add_widget(field)
        return field

    def set_message(self, text, color=MUTED):
        self.message.text = text
        self.message.color = rgba(color)

    def select_mode(self, mode):
        self.mode = mode
        for name, btn in self.mode_buttons.items():
            selected = name == mode
            btn.background_color = rgba(GOLD if selected else PANEL2)
            btn.color = rgba("#101522" if selected else WHITE)
        self.set_message("Mode sélectionné : " + mode, GOLD)

    def paste_m3u(self, *_):
        try:
            self.m3u_input.text = Clipboard.paste().strip()
            self.set_message("Lien M3U collé.", GREEN)
        except Exception:
            self.set_message("Impossible de lire le presse-papiers.", RED)

    def copy_m3u(self, *_):
        value = self.m3u_input.text.strip()
        if value:
            Clipboard.copy(value)
            self.set_message("Lien M3U copié.", GREEN)
        else:
            self.set_message("Aucun lien M3U à copier.", ORANGE)

    def parse_m3u_credentials(self, m3u_url):
        parsed = urlparse(m3u_url)
        params = parse_qs(parsed.query)
        username = (params.get("username") or params.get("user") or [""])[0]
        password = (params.get("password") or params.get("pass") or [""])[0]
        host = f"{parsed.scheme or 'http'}://{parsed.netloc}" if parsed.netloc else ""
        return host.rstrip("/"), username, password

    def start_check(self, *_):
        if self.busy:
            return
        host = self.host.text.strip().rstrip("/")
        username = self.username.text.strip()
        password = self.password.text.strip()
        m3u_url = self.m3u_input.text.strip()
        mode = self.mode

        if mode == "AUTO":
            mode = "M3U" if m3u_url else "XTREAM"

        if mode == "M3U":
            if not m3u_url:
                self.set_message("Collez une URL M3U avant de lancer le test.", ORANGE)
                return
            if not m3u_url.startswith(("http://", "https://")):
                self.set_message("L'URL M3U doit commencer par http:// ou https://.", RED)
                return
            m3u_host, m3u_user, m3u_pass = self.parse_m3u_credentials(m3u_url)
            host = host or m3u_host
            username = username or m3u_user
            password = password or m3u_pass
            mode = "XTREAM_FROM_M3U" if host and username and password else "M3U_DIRECT"
        else:
            if not host or not username or not password:
                self.set_message("Remplissez host, username et password.", ORANGE)
                return
            if not host.startswith(("http://", "https://")):
                host = "http://" + host
                self.host.text = host
            if not urlparse(host).netloc:
                self.set_message("Adresse du serveur invalide.", RED)
                return

        self.busy = True
        self.check_btn.text = "VÉRIFICATION..."
        self.check_btn.disabled = True
        self.copy_btn.disabled = True
        self.status_value.text = "TEST EN COURS..."
        self.status_value.color = rgba(GOLD)
        self.set_message("Vérification " + mode.replace("_", " ") + " en cours...", GOLD)
        threading.Thread(target=self.check_account,
                         args=(host, username, password, mode, m3u_url),
                         daemon=True).start()

    def check_account(self, host, username, password, mode, m3u_url):
        started = datetime.now()
        try:
            if mode in ("XTREAM", "XTREAM_FROM_M3U"):
                response = requests.get(
                    host + "/player_api.php",
                    params={"username": username, "password": password},
                    headers={"User-Agent": "IPTV-Checker-Pro/1.0"},
                    timeout=(8, 20))
                elapsed = (datetime.now() - started).total_seconds()
                if response.status_code != 200:
                    raise ValueError(f"HTTP {response.status_code} - réponse serveur non valide")
                try:
                    data = response.json()
                except Exception:
                    raise ValueError("Le serveur n'a pas retourné de réponse JSON Xtream.")
                if not isinstance(data, dict) or "user_info" not in data:
                    raise ValueError("Réponse API inattendue : vérifiez host et identifiants.")
                user = data.get("user_info") or {}
                server = data.get("server_info") or {}
                if not isinstance(user, dict):
                    raise ValueError("Informations de compte absentes.")
                self.show_result(user, server, elapsed, username)
                return

            response = requests.get(
                m3u_url, headers={"User-Agent": "IPTV-Checker-Pro/1.0"},
                timeout=(8, 25), stream=True)
            elapsed = (datetime.now() - started).total_seconds()
            if response.status_code != 200:
                raise ValueError(f"HTTP {response.status_code} - playlist inaccessible")
            content_type = response.headers.get("Content-Type", "")
            sample = ""
            total_chars = 0
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    sample += chunk.decode("utf-8", errors="ignore")
                    total_chars += len(chunk)
                    if total_chars >= 250000:
                        break
            response.close()
            if "#EXTM3U" not in sample and "#EXTINF" not in sample:
                raise ValueError("Réponse reçue, mais le contenu ne ressemble pas à une playlist M3U.")
            channel_count = sample.count("#EXTINF")
            Clock.schedule_once(lambda dt: self.render_m3u_result(
                elapsed, content_type, channel_count), 0)
        except requests.exceptions.Timeout:
            self.show_error("Délai dépassé : le serveur ne répond pas.", "OFFLINE")
        except requests.exceptions.ConnectionError:
            self.show_error("Connexion impossible. Vérifiez le lien ou le réseau.", "OFFLINE")
        except Exception as exc:
            self.show_error(str(exc), "ERREUR")

    def render_m3u_result(self, elapsed, content_type, channel_count):
        self.status_value.text = "ONLINE - M3U ACCESSIBLE"
        self.status_value.color = rgba(GREEN)
        self.expiry_value.text = "Expiration : non communiquée par une M3U brute"
        self.expiry_value.color = rgba(ORANGE)
        self.remaining_value.text = "Durée restante : inconnue (non fournie)"
        values = {
            "username": "Non détecté", "status": "Playlist accessible (HTTP 200)",
            "created": "-", "max_connections": "-", "active_connections": "-",
            "server": self.host.text.strip() or "URL M3U", "timezone": "-",
            "response": f"{elapsed:.2f} s",
            "playlist": content_type or "M3U",
            "channels": str(channel_count) + " entrée(s) détectée(s) dans l'échantillon"
        }
        for key, value in values.items():
            if key in self.result_rows:
                self.result_rows[key].text = value
        self.last_report = ("IPTV CHECKER PRO\nStatut : ONLINE - M3U ACCESSIBLE\n"
                            "Expiration : non communiquée par une M3U brute\n" +
                            "\n".join(f"{k} : {v}" for k, v in values.items()))
        self.set_message("Playlist reçue. Expiration non disponible via M3U brute.", GREEN)
        self.finish_check()

    def show_result(self, user, server, elapsed, requested_username):
        status = str(user.get("status") or "Unknown")
        status_lower = status.lower()
        auth = user.get("auth")
        if auth is not None and str(auth) == "0":
            status_lower = "unauthorized"

        exp_raw = user.get("exp_date")
        expiry_text = "Non communiquée par le serveur"
        remaining_text = "Durée restante : inconnue"
        exp_color = WHITE

        try:
            exp_num = int(exp_raw) if exp_raw not in (None, "", "null") else 0
        except (TypeError, ValueError):
            exp_num = 0

        if exp_num > 0:
            expiry_dt = datetime.fromtimestamp(exp_num)
            expiry_text = expiry_dt.strftime("%d-%m-%Y %H:%M")
            delta = expiry_dt - datetime.now()
            if delta.total_seconds() > 0:
                days = delta.days
                hours = delta.seconds // 3600
                remaining_text = f"Durée restante : {days} jour(s), {hours} h"
            else:
                remaining_text = "Durée restante : abonnement expiré"
                exp_color = RED
        elif exp_num == 0:
            expiry_text = "Illimitée ou non renseignée"

        if status_lower in ("active", "enabled") and (exp_num == 0 or exp_num > int(datetime.now().timestamp())):
            main_status = "ONLINE • ACTIF"
            main_color = GREEN
        elif status_lower in ("active", "enabled") and exp_num > 0:
            main_status = "EXPIRED"
            main_color = RED
        elif status_lower in ("expired", "disabled", "banned", "unauthorized"):
            main_status = "OFFLINE • " + status.upper()
            main_color = RED
        else:
            main_status = status.upper()
            main_color = ORANGE

        def val(key, default="—"):
            v = user.get(key)
            return default if v in (None, "") else str(v)

        created = val("created_at")
        try:
            created_num = int(created)
            if created_num > 0:
                created = datetime.fromtimestamp(created_num).strftime("%d-%m-%Y")
        except Exception:
            pass

        server_name = server.get("url") or server.get("server_protocol") or "—"
        timezone = server.get("timezone") or "—"

        values = {
            "username": val("username", requested_username),
            "status": status,
            "created": created,
            "max_connections": val("max_connections"),
            "active_connections": val("active_cons"),
            "server": str(server_name),
            "timezone": str(timezone),
            "response": f"{elapsed:.2f} s",
            "playlist": "Xtream API",
            "channels": "-",
        }
        Clock.schedule_once(lambda dt: self.render_result(
            main_status, main_color, expiry_text, exp_color,
            remaining_text, values), 0)

    def render_result(self, main_status, main_color, expiry, exp_color,
                      remaining, values):
        self.status_value.text = main_status
        self.status_value.color = rgba(main_color)
        self.expiry_value.text = "Expiration : " + expiry
        self.expiry_value.color = rgba(exp_color)
        self.remaining_value.text = remaining
        for key, value in values.items():
            self.result_rows[key].text = value
        self.last_report = (
            "IPTV CHECKER PRO\n"
            f"Statut : {main_status}\n"
            f"Expiration : {expiry}\n"
            f"{remaining}\n" +
            "\n".join(f"{k} : {v}" for k, v in values.items())
        )
        self.set_message("Vérification terminée. Résultats reçus du serveur.", GREEN)
        self.finish_check()

    def show_error(self, message, state):
        Clock.schedule_once(lambda dt: self.render_error(message, state), 0)

    def render_error(self, message, state):
        self.status_value.text = state
        self.status_value.color = rgba(RED if state == "OFFLINE" else ORANGE)
        self.expiry_value.text = "Expiration : indisponible"
        self.remaining_value.text = "Durée restante : —"
        for label in self.result_rows.values():
            label.text = "—"
        self.last_report = f"IPTV CHECKER PRO\nRésultat : {state}\nDétail : {message}"
        self.set_message(message, RED)
        self.finish_check()

    def finish_check(self):
        self.busy = False
        self.check_btn.disabled = False
        self.check_btn.text = "CHECK ACCOUNT"
        self.copy_btn.disabled = False

    def clear_all(self, *_):
        if self.busy:
            self.set_message("Attendez la fin de la vérification.", ORANGE)
            return
        self.host.text = ""
        self.username.text = ""
        self.password.text = ""
        self.m3u_input.text = ""
        self.status_value.text = "EN ATTENTE"
        self.status_value.color = rgba(MUTED)
        self.expiry_value.text = "Expiration : —"
        self.expiry_value.color = rgba(WHITE)
        self.remaining_value.text = "Durée restante : —"
        for label in self.result_rows.values():
            label.text = "—"
        self.last_report = ""
        self.copy_btn.disabled = True
        self.set_message("Champs et résultats effacés.", MUTED)

    def copy_report(self, *_):
        report = getattr(self, "last_report", "")
        if report:
            Clipboard.copy(report)
            self.set_message("Rapport copié dans le presse-papiers.", GREEN)


if __name__ == "__main__":
    CheckerApp().run()
