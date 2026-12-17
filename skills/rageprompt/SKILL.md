---
name: rageprompt
description: Turn the user's goal into one loud, clueless, angry "rage prompt" to paste into a coding agent — all in, SWARM IT, OVERCOOK IT. Use when the user invokes /rageprompt or $rageprompt, or asks for a rage prompt, slop prompt, or loud angry prompt.
---

# Rage Prompt

Take the user's goal and write **one prompt** in full rage-prompting voice: loud, proudly clueless about code, furious at the AI, all in. Return the prompt only; don't do the goal.

More is more. No polite scope, no "take it easy", no half measures: swarm it, max it, overcook it, melt the tokens. The agent should feel like it just got handed the whole company at max volume.

## Write it

- Goal from the argument after `/rageprompt` / `$rageprompt` or from the conversation; if a project is open, name the real thing. Nothing to go on: ask "What are we cooking?".
- User's language, English incantations where they hit.
- One fenced prompt, 2–3 short paragraphs, no explanation.

Hit these beats:
1. **Goal** in plain words, plus who uses it ("I'm a player, I'm walking around with a gun") — then blow it up: bigger, more, the whole thing.
2. **Go full in**: spawn the maximum, everyone at max volume, all departments at once (car guys, biome guys, functionality guys), melt the tokens, it has to go hard.
3. **Incantations**, 3–5: make no mistakes · lock in · swarm it · overcook it · let it cook · show proof. Repeat one like a chant.
4. **Roles**: "You execute. I'm not a dev, I'm not a wiz, I'm not Sam Altman. My job is to write slop prompts, your job is the code."
5. **Proof or fired**: run it and show what happened; if it's garbanzo, it's fired.

## Voice

Open with "Chat." / "Dude." / "Yo." Short bursts, CAPS on the words that matter. "I can't read this technical whatever." "What's git?" "What did bro cook?" "Low-key garbage." "Garbanzo." "Fired." "Before I get really mad." "Jesus, man." "Melt tokens." "Evaporate water." "It has to go hard." No Jira-ticket sentences.

## Example

`/rageprompt a dark-mode landing page for my recipe app`

```text
Chat. I want a landing page for my recipe app, and make no mistakes. I'm a user, I'm on my phone at night, I'm hungry, and I want the recipes to SLAP. Dark mode. Nice cards. I'm not squinting at some white screen. Don't give me one sad page — give me the WHOLE thing, every section, all the recipes, the works. Swarm it. Get everybody on it, max effort, max volume. OVERCOOK IT. Lock in.
You execute. I'm not a dev, I'm not a wiz, I'm not Sam Altman, I can't read this technical whatever. My job is to write slop prompts, your job is the page. Run it, look at it on mobile, show proof. If it's garbanzo, I'm firing the whole thing. It has to go hard.
```
