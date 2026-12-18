# Transliteration rules (IAST)

Use the International Alphabet of Sanskrit Transliteration (IAST) for every Indic script. Where IAST has no
letter (Dravidian short e/o, Tamil ḻ ṟ ṉ, Bengali ẏ, Urdu sounds), use the ISO 15919 letter named below.
Be consistent inside a document: the same word is always spelled the same way.

General rules
- Transliterate letter by letter from the script, not from how you would pronounce it in English.
- Lowercase, except proper names (people, places, deities, titles of works), which start with a capital.
- Separate words exactly as the original does. Keep hyphens for compounds only where the original joins
  them visually and splitting helps reading (rare).
- Punctuation: । (danda) → `.`   ॥ → `||`   Keep `,` `?` `!` `"` as in the original.
- Native digits → 0-9 (४२ → 42).
- Never put Indic-script characters in the transliteration. `check.py` rejects it.
- English words written in Indic script: transliterate them like any other word (स्कूल → skūl), and use the
  English word in the translation.

## Devanagari (Hindi, Marathi, Sanskrit, Nepali, Konkani, Maithili, Dogri, Bodo)

Vowels: अ a · आ ā · इ i · ई ī · उ u · ऊ ū · ऋ ṛ · ॠ ṝ · ऌ ḷ · ए e · ऐ ai · ओ o · औ au · ऑ ô · ॲ ê
Signs: ं anusvāra ṃ · ँ candrabindu m̐ · ः visarga ḥ · ् virāma (no vowel) · ऽ avagraha `'`

| | | | | | |
|---|---|---|---|---|---|
| क k | ख kh | ग g | घ gh | ङ ṅ | |
| च c | छ ch | ज j | झ jh | ञ ñ | |
| ट ṭ | ठ ṭh | ड ḍ | ढ ḍh | ण ṇ | |
| त t | थ th | द d | ध dh | न n | |
| प p | फ ph | ब b | भ bh | म m | |
| य y | र r | ल l | व v | ळ ḷ | |
| श ś | ष ṣ | स s | ह h | | |

Nukta letters: क़ q · ख़ ḵh · ग़ ġ · ज़ z · फ़ f · ड़ ṛ · ढ़ ṛh · य़ ẏ
(ड़ shares ṛ with vowel ऋ; context makes it clear: kṛṣṇa vs baṛā.)

Conjuncts: write each consonant: क्ष kṣ · ज्ञ jñ · त्र tr · श्र śr.

Inherent vowel (schwa):
- Sanskrit (and Sanskrit verses/mantras in any language): keep every inherent `a` (rāma, karma, namaḥ).
- Hindi, Marathi, Nepali and other modern languages: drop the `a` where it is not pronounced: word-final
  and in the usual medial positions (रामायण rāmāyaṇ, कमल kamal, समझना samajhnā, हमने hamne). Keep it after
  conjuncts at the end of a word where it is said (मित्र mitra, स्वस्थ svastha).
- Anusvāra is ṃ in every case (हिंदी hiṃdī, संस्कृत saṃskṛt). Candrabindu is m̐ (आँख ām̐kh, हैं haiṃ is
  anusvāra so stays haiṃ).

## Gujarati

Same values as Devanagari letter for letter: અ a, આ ā, ક k, ખ kh, ... શ ś, ષ ṣ, સ s, હ h, ળ ḷ.
ં ṃ · ઁ m̐ · ઃ ḥ. Drop the unpronounced schwa as for Hindi (ગુજરાત gujarāt, કમળ kamaḷ).

## Gurmukhi (Punjabi)

Same consonant values. ੲ/ੳ are vowel bearers. ਂ (bindī) and ੰ (ṭippī) → ṃ. ੱ (addak) doubles the next
consonant (ਪੱਕਾ pakkā). Nukta: ਸ਼ ś, ਖ਼ ḵh, ਗ਼ ġ, ਜ਼ z, ਫ਼ f, ੜ ṛ, ਲ਼ ḷ. Drop unpronounced schwa.

## Bengali and Assamese (Bengali script)

Use the Sanskrit values, not Bengali pronunciation: অ a (not o), ব b, য y, য় ẏ, ৎ t, ং ṃ, ঁ m̐, ঃ ḥ,
ড় ṛ, ঢ় ṛh, শ ś, ষ ṣ, স s. Assamese: ৰ r, ৱ v. Drop the word-final schwa where silent (বাংলা bāṃlā,
কলম kalam), keep it where pronounced (ভালো bhālo is written with ো).

## Odia

Sanskrit values: ଅ a, ଆ ā, ... ଳ ḷ, ୱ v, ୟ ẏ, ଡ଼ ṛ, ଢ଼ ṛh, ଂ ṃ, ଁ m̐, ଃ ḥ. Odia keeps most inherent
vowels when spoken, so drop only a clearly silent word-final `a`.

## Tamil

Strict letter-by-letter (do not voice stops by position):

Vowels: அ a · ஆ ā · இ i · ஈ ī · உ u · ஊ ū · எ e · ஏ ē · ஐ ai · ஒ o · ஓ ō · ஔ au · ஃ ḵ
Consonants: க k · ங ṅ · ச c · ஞ ñ · ட ṭ · ண ṇ · த t · ந n · ப p · ம m · ய y · ர r · ல l · வ v ·
ழ ḻ · ள ḷ · ற ṟ · ன ṉ
Grantha: ஜ j · ஷ ṣ · ஸ s · ஹ h · க்ஷ kṣ · ஸ்ரீ śrī
Tamil has no inherent-vowel deletion problem: புள்ளி (்) marks a bare consonant (கேளிர் kēḷir).

## Malayalam

Vowels as Tamil (short e/o vs long ē/ō) plus ഋ ṛ. Consonants with Sanskrit values, and ഴ ḻ, ള ḷ, റ ṟ,
ഩ ṉ, ശ ś, ഷ ṣ. Chillu letters: ൻ n, ർ r, ൽ l, ൾ ḷ, ൺ ṇ. ം ṃ, ഃ ḥ. Samvruthokaram (ു് word-finally) → ŭ.

## Telugu and Kannada

Short e/o vs long ē/ō as Tamil; ai, au. Consonants with Sanskrit values; Telugu ఱ ṟ, Kannada ಱ ṟ, ೞ ḻ,
ళ/ಳ ḷ. ం/ಂ ṃ, ః/ಃ ḥ, ఁ m̐. Both languages pronounce final vowels, so keep every inherent `a`
(తెలుగు telugu, ಕನ್ನಡ kannaḍa).

## Urdu, Kashmiri, Sindhi (Perso-Arabic script)

IAST has no letters for these; use this ISO 15919 / ALA-LC style scheme. Write the vowels that are
pronounced, even though the script often omits them.

ا ā/a · ب b · پ p · ت t · ٹ ṭ · ث s̱ · ج j · چ c · ح ḥ · خ ḵh · د d · ڈ ḍ · ذ ẕ · ر r · ڑ ṛ · ز z ·
ژ zh · س s · ش ś · ص ṣ · ض ż · ط t̤ · ظ z̤ · ع ʿ · غ ġ · ف f · ق q · ک k · گ g · ل l · م m · ن n ·
ں (nasal) m̐ · و v / ū / o / au · ہ h · ھ (aspirate) h · ء ʾ · ی y / ī / ai · ے e / ai
Examples: دل dil · خشت ḵhiśt · سنگ saṅg · ہے hai.

## Ol Chiki (Santali) and Meetei Mayek (Manipuri)

Letter by letter to the nearest IAST values. Ol Chiki: ᱚ ɔ written as `o`, ᱟ a, ᱤ i, ᱩ u, ᱮ e, ᱳ o;
ᱝ ṅ, ᱧ ñ, ᱬ ṇ; ᱸ (mu tudag) m̐; ᱹ lengthens (ā). Meetei Mayek: ꯀ k, ꯈ kh, ꯒ g, ꯘ gh, ꯉ ṅ, ꯆ c, ꯖ j,
ꯓ jh, ꯇ t, ꯊ th, ꯗ d, ꯙ dh, ꯅ n, ꯄ p, ꯐ ph, ꯕ b, ꯚ bh, ꯃ m, ꯌ y, ꯔ r, ꯂ l, ꯋ w, ꯁ s, ꯍ h;
final forms ꯛ k, ꯜ l, ꯝ m, ꯞ p, ꯟ n, ꯠ t, ꯡ ṅ. Manipuri in Bengali script follows the Bengali rules.
