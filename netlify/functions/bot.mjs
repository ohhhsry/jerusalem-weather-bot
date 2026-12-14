// Telegram webhook: replies instantly to buttons, commands and free-text questions
import { replyFor, KEYBOARD } from "../lib/core.mjs";

export default async (req) => {
  if (req.method !== "POST") return new Response("ok");
  const secret = process.env.WEBHOOK_SECRET;
  if (secret && req.headers.get("x-telegram-bot-api-secret-token") !== secret) return new Response("forbidden", { status: 403 });
  let up; try { up = await req.json() } catch { return new Response("ok") }
  const m = up.message || up.edited_message;
  if (!m || !m.chat || !m.text) return new Response("ok");
  let text;
  try { text = await replyFor(m.text) }
  catch (e) { console.error(e); text = "😕 ما قدرت أجيب الطقس هلأ، جرّب كمان شوي." }
  // reply inside the webhook response — no extra API call needed
  return Response.json({ method: "sendMessage", chat_id: m.chat.id, text, parse_mode: "HTML", disable_web_page_preview: true, reply_markup: KEYBOARD });
};

export const config = { path: "/tg" };
