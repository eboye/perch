'use strict';
// Community Notes: the context readers added to a post ("Readers added context…"). X sends the
// note shown under a post as the tweet's `birdwatch_pivot`: its text (`subtitle.text`) shows each
// link shortened ("example.org/some/pa…"), and `subtitle.entities` mark those ranges as links to
// t.co short links. The note's translation data, when present, has the real URLs.

// -> { id, title, text, parts, url } or null.
// `parts`: the text split into [{ text, url? }] (links where X marked them) — joined, it's `text`.
// `url`: the note on X (where it can be rated). Only https links are kept.
function parseNote(raw) {
	const pivot = raw?.birdwatch_pivot;
	if (!pivot || typeof pivot !== 'object') return null;
	const text = typeof pivot.subtitle?.text === 'string' ? pivot.subtitle.text : '';
	if (!text.trim()) return null;

	const real = new Map();
	const translated = pivot.note?.grok_translated_community_note_with_availability?.data?.rich_text_entities;
	for (const entity of Array.isArray(translated) ? translated : []) {
		const { url, expanded_url: expanded } = entity?.ref || {};
		if (typeof url === 'string' && isWebUrl(expanded)) real.set(url, expanded);
	}

	const parts = [];
	let at = 0;
	const links = (Array.isArray(pivot.subtitle.entities) ? pivot.subtitle.entities : [])
		.filter((e) => Number.isInteger(e?.fromIndex) && Number.isInteger(e?.toIndex) && e.fromIndex < e.toIndex && isWebUrl(e.ref?.url))
		.sort((a, b) => a.fromIndex - b.fromIndex);
	for (const entity of links) {
		if (entity.fromIndex < at || entity.toIndex > text.length) continue; // overlapping or out of range
		if (entity.fromIndex > at) parts.push({ text: text.slice(at, entity.fromIndex) });
		parts.push({ text: text.slice(entity.fromIndex, entity.toIndex), url: real.get(entity.ref.url) || entity.ref.url });
		at = entity.toIndex;
	}
	if (at < text.length) parts.push({ text: text.slice(at) });
	// (Trailing spaces and line breaks X leaves at the end.)
	const last = parts[parts.length - 1];
	if (last && !last.url) last.text = last.text.trimEnd();
	if (last && !last.text) parts.pop();

	const url = [pivot.destinationUrl, pivot.callToAction?.destinationUrl].find((u) => typeof u === 'string' && /^https:\/\//.test(u)) || null;
	return {
		id: pivot.note?.rest_id ? String(pivot.note.rest_id) : null,
		title: (typeof pivot.shorttitle === 'string' && pivot.shorttitle) || (typeof pivot.title === 'string' && pivot.title) || 'Readers added context',
		text: parts.map((p) => p.text).join(''),
		parts,
		url,
	};
}

function isWebUrl(value) {
	return typeof value === 'string' && /^https?:\/\//.test(value);
}

module.exports = { parseNote };
