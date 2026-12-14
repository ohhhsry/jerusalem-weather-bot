// Runs every 5 minutes: 6 AM morning message, 9 PM tomorrow summary, rain alert ~1 hour before
import { fetchAll, fetchLong, morningMsg, eveningMsg, alertMsg, nowParts, send } from "../lib/core.mjs";

export default async () => {
  const chats = (process.env.CHAT_IDS || "").split(",").map(s => s.trim()).filter(Boolean);
  if (!process.env.TELEGRAM_TOKEN || !chats.length) { console.log("not configured"); return }
  const n = nowParts();
  if (n.min >= 5 || n.hr < 6) return;           // first tick of each hour; quiet from midnight to 6
  const msgs = [], D = await fetchAll();
  if (n.hr === 6) msgs.push(morningMsg(D, await fetchLong().catch(() => null)));
  else if (n.hr === 21) msgs.push(eveningMsg(D));
  const a = alertMsg(D); if (a) msgs.push(a);
  for (const c of chats) for (const m of msgs) await send(c, m);
  console.log(n.key, "sent", msgs.length);
};

export const config = { schedule: "*/5 * * * *" };
