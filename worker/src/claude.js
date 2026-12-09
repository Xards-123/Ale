import { systemPrompt } from "./prompt.js";

// Returns { reply, needs_human }. Customer text is untrusted: it goes inside tags
// and the system prompt tells the model to treat it as data only.
export async function askClaude(env, userText) {
  const res = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: {
      "x-api-key": env.ANTHROPIC_API_KEY,
      "anthropic-version": "2023-06-01",
      "content-type": "application/json",
    },
    body: JSON.stringify({
      model: env.CLAUDE_MODEL || "claude-sonnet-5-5",
      max_tokens: 600,
      system: systemPrompt(env),
      messages: [{ role: "user", content: `<customer_message>\n${userText.slice(0, 2000)}\n</customer_message>` }],
    }),
  });
  if (!res.ok) throw new Error(`Claude API ${res.status}: ${await res.text()}`);
  const data = await res.json();
  const text = data.content.filter((b) => b.type === "text").map((b) => b.text).join("");
  try {
    const out = JSON.parse(text.replace(/^```(json)?|```$/g, "").trim());
    return { reply: String(out.reply || "").slice(0, 1500), needs_human: Boolean(out.needs_human) };
  } catch {
    return { reply: "", needs_human: true }; // never send malformed output
  }
}
