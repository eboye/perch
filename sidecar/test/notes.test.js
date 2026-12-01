'use strict';
// node --test: Community Notes under posts (X's `birdwatch_pivot`), in the shape X sends.

const test = require('node:test');
const assert = require('node:assert/strict');
const { parseNote } = require('../src/notes');

// The note's text shows each link shortened; entities mark those ranges as t.co links.
const lead = 'The photo is from 2019, not this week. ';
const first = 'example.org/2019/photo-of-…';
const second = 'news.example.com/story';
const text = `${lead}\n\n${first} ${second}\n`;
const at = (s) => text.indexOf(s);

const pivot = {
	callToAction: { destinationUrl: 'https://twitter.com/i/birdwatch/t/1900000000000000002?source=6', prompt: 'Do you find this helpful?', title: 'Rate' },
	destinationUrl: 'https://twitter.com/i/birdwatch/t/1900000000000000002?source=6',
	footer: { entities: [], text: 'Context is written by people' },
	footerIconType: 'BirdwatchV1Icon',
	iconType: 'BirdwatchV1Icon',
	note: {
		grok_translated_community_note_with_availability: {
			data: {
				rich_text_entities: [{ from_index: at(first), to_index: at(first) + first.length, ref: { url: 'https://t.co/abc123', expanded_url: 'https://example.org/2019/photo-of-the-day', type: 'TimelineUrl' } }],
				translation_available: false,
			},
			is_available: false,
		},
		language: 'en',
		rest_id: '1900000000000000001',
	},
	shorttitle: 'Readers added context',
	subtitle: {
		entities: [
			{ fromIndex: at(first), toIndex: at(first) + first.length, ref: { type: 'TimelineUrl', url: 'https://t.co/abc123', urlType: 'ExternalUrl' } },
			{ fromIndex: at(second), toIndex: at(second) + second.length, ref: { type: 'TimelineUrl', url: 'https://t.co/zzz999', urlType: 'ExternalUrl' } },
		],
		text,
	},
	title: 'Readers added context they thought people might want to know',
	visualStyle: 'Default',
};

test('a post with a note: its title, its text with the links X marked, and the note on X', () => {
	assert.deepEqual(parseNote({ birdwatch_pivot: pivot }), {
		id: '1900000000000000001',
		title: 'Readers added context',
		text: `${lead}\n\n${first} ${second}`,
		parts: [
			{ text: `${lead}\n\n` },
			{ text: first, url: 'https://example.org/2019/photo-of-the-day' }, // the real URL, where X sent it
			{ text: ' ' },
			{ text: second, url: 'https://t.co/zzz999' }, // else the short link (it still opens)
		],
		url: 'https://twitter.com/i/birdwatch/t/1900000000000000002?source=6',
	});
});

test('emoji before a link: the ranges still line up (both sides count UTF-16 units)', () => {
	const t = '🙂 See example.org/x';
	const note = parseNote({ birdwatch_pivot: { subtitle: { text: t, entities: [{ fromIndex: t.indexOf('example'), toIndex: t.length, ref: { url: 'https://t.co/q' } }] } } });
	assert.deepEqual(note.parts, [{ text: '🙂 See ' }, { text: 'example.org/x', url: 'https://t.co/q' }]);
});

test('no note, or nothing usable in it: nothing shown; bad links are left as text', () => {
	assert.equal(parseNote({}), null);
	assert.equal(parseNote(null), null);
	assert.equal(parseNote({ birdwatch_pivot: { ...pivot, subtitle: { text: '   ' } } }), null);
	assert.deepEqual(parseNote({ birdwatch_pivot: { subtitle: { text: 'Context.' } } }), { id: null, title: 'Readers added context', text: 'Context.', parts: [{ text: 'Context.' }], url: null });
	const odd = parseNote({ birdwatch_pivot: { subtitle: { text: 'abc def', entities: [{ fromIndex: 0, toIndex: 3, ref: { url: 'javascript:alert(1)' } }, { fromIndex: 2, toIndex: 99, ref: { url: 'https://t.co/x' } }] } } });
	assert.deepEqual(odd.parts, [{ text: 'abc def' }]);
	assert.equal(parseNote({ birdwatch_pivot: { ...pivot, destinationUrl: 'javascript:alert(1)', callToAction: {} } }).url, null);
});
