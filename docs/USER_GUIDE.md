# User guide

Open a manuscript with the toolbar or drag it into the window. Choose a `.ksproj` destination; the original
is never overwritten. The left panel displays the source and line boxes. The right panel lists generated
lines and editable text. A small dot before each line shows the model's uncertainty (green higher
confidence, yellow moderate, orange high, red very high, grey no score); verified lines show a green ✓
instead. Rows themselves stay white, so the only colors inside the text are your tags and highlights.
Selecting a list row highlights its parent source line.
Hovering over a listed transcription temporarily highlights the same source box without changing selection.

At first startup, accept **Install model**; the application cannot transcribe until this one-time,
approximately 1.34 GB download has completed and passed its integrity checks. You can defer it and install it
later from **Models > Model Manager**. Documents are not uploaded, and the model is used offline afterward.

Then choose **Transcribe**. Work completed before cancellation or a later error is committed incrementally.
A page can be opened directly with the toolbar selector or **View > Go to page…**; Previous/Next remain
available for sequential review. While transcription runs, live line boxes use the stored detection geometry
immediately and remain aligned with the lower-resolution viewer image.
A page with no detected lines is marked as a segmentation failure;
this is not evidence that the page is blank. Edits are stored separately from the original machine output.
Mark a line verified only after comparison with the manuscript.

**Review > Auto Save** is enabled by default and persists across launches. Turn it off if you prefer explicit
**Ctrl+S** (macOS: **⌘S**) saves; KurrentScholar still protects the active edit before switching context or closing.

Drag the divider between the line list and transcription editor to give the editor more or less height.
The text-size control is remembered across launches. Select text and use `x²` / `x₂` (or
**Ctrl+.** / **Ctrl+,**) for superscript and subscript. The special-character menu includes German
letters and common archival signs; normal Unicode keyboard input is preserved. Pasted text is inserted
without formatting. **Clear format** removes highlights, tags, superscript, and subscript from the selection.

Tags and highlights belong to exactly the words they were given to: typing next to a marked word does not
extend the mark, while corrections inside the marked words remain part of it. Undo never removes marks
that were already saved when the line was opened.

### Highlights

**Highlight** marks the selected text, or the word at the cursor, in the color used last. The arrow beside
the button (or right-click > **Highlight**) offers Yellow, Green, Blue, Pink, and Orange; choosing another
color for highlighted words recolors them. Remove a highlight with the arrow menu, by right-clicking the
word (**Remove highlight**), with **✕** in the row below the editor, or with **Clear format**. Tagged words
keep their tag's color and are not highlighted; remove the tag first if you want to highlight them.

### Tags

Tags record what a word is: Person, Place, Organization, Date, Unclear, or a name you type yourself. Select
the words (or place the cursor inside a single word) and press **Tag…** (**Ctrl+Shift+G**), or right-click
the word and choose **Tag as**. Names you have used before in the project are offered again, so a custom tag
such as "Pfarrer" keeps one spelling and one color.

A tag's name is shown as a small colored label directly after the tagged words in the line list. In the
editor, tagged words are colored and underlined, and hovering shows the tag. The row below the editor
("In this line") lists the line's tags and highlights in text order. Click an entry to select its words, or
**✕** to remove it; right-clicking a tagged word also offers **Remove tag**. To change a tag, tag the same
words again with another name.

**Review > Tags and highlights…** lists every tag and highlight with its words, page, and line. Filter by
tag or highlight color, search the text, and double-click a row to open the line with those words
selected. Word exports show each tag's name after its words in the tag's color and keep highlight colors; CSV and Excel name the tagged words (for example
`Person: Matthias Müller; Place: Wien`); JSON lists each tag with its text and character offsets. Plain-text
export deliberately contains only the characters.

### Reading order

Lines are first listed in the order in which they were detected, top to bottom. When a page should be read
differently, for example a marginal note after the main text beside it, drag a line to its place in the
line list, or select it and use **Review > Reading order > Move line up / Move line down**
(**Alt+↑ / Alt+↓**; macOS: **⌥↑ / ⌥↓**). The same commands are on the line list's right-click menu. The
numbers in the list, the numbered labels on the page boxes, and every export follow the new order.
**Restore detected order** returns the page to the detected order, and **View > Show reading order on page**
hides or shows the numbered labels. Changing the order never changes text, tags, or review status.

### Project upgrades

Opening a project made by an earlier version upgrades its schema once (KurrentScholar 1.1 introduced
schema 2, and the editable reading order introduced schema 3). Before changing the original, the
application creates a sibling recovery copy named `.schema-v1-backup.ksproj` or `.schema-v2-backup.ksproj`
that the earlier version can still open; keep it until the upgraded project has been checked. Older
versions cannot open an upgraded project.

Use **Recognition model** to inspect or change the checkpoint assigned to a project. Existing projects
retain their recorded checkpoint. Changing a processed project first creates a separate backup and then
clears derived line results, because outputs from two models must not be mixed. Install the desired pinned
model in **Models > Model Manager** before selecting it. The Model Manager names who developed the
selected model and links to its model card. If an earlier version installed a model that is no longer
offered, **Remove unused downloads** frees that space. **Help > Third-party licences** opens the license
texts of all components included in the application.

After correcting a representative sample, mark each completed line verified and choose **Evaluate
corrections**. The report gives CER, WER, exact-line rate, and results by model-score band. With no verified
lines, KurrentScholar correctly refuses to claim an accuracy figure.

New projects find lines with kraken's neural baseline detector; on Intel Macs, where kraken is not
available, with the built-in OpenCV detector. kraken needs roughly 10–30 seconds per page on a laptop
processor, a fraction of the time the recognition of that page's lines takes. A project keeps the detector that found its existing lines, also when you transcribe
further pages after an update, so old and new boxes are never mixed. A project whose lines came from
kraken cannot be continued on an Intel Mac except by re-segmenting it.

Choose **Re-segment** after a line-detector update, to move an older project to the current detector, or
when you deliberately want to replace all current boxes and OCR output. KurrentScholar first creates a timestamped `.ksproj` backup beside the open project.
Corrections and review decisions remain available in that backup but are not automatically transferable
to changed line geometry.

The top-level **Export** menu provides all output formats. Exports can use corrected or
machine text and retain page/line information; line numbers follow the page's reading order. CSV cells beginning with
spreadsheet formula characters are neutralized. JSON contains model/software provenance and both text
versions. Word preserves superscript, subscript, highlights, and tags; CSV, Excel, and JSON expose explicit
tag/annotation fields (see Tags above). DOCX uncertainty is a review aid, not calibrated accuracy. Every
export names the recognition model, its developers, and how to cite it.

**Export > Export PAGE XML (Transkribus, eScriptorium)…** writes a ZIP with one JPEG per transcribed page
and a `page/` folder holding a PAGE XML file (2019 schema) of the same name, the layout Transkribus itself
uses. Each line keeps its outline, its baseline where the line detector found one, its place in the
reading order, and the corrected text (machine text where no correction was made, with its confidence).
Tags travel in Transkribus's notation (Person, Place, Organization, Date, and Unclear become its
`person`, `place`, `organization`, `date`, and `unclear` tags; your own names become custom tags), as do
superscript and subscript. Highlights are not part of PAGE XML. The original document must be available,
because the page images are rendered from it.

## Keyboard shortcuts

The same shortcuts work on Windows and macOS; on a Mac, press **⌘ Command** wherever this table says
**Ctrl**. Menus always show the shortcut in the platform's own notation.

| Action | Shortcut |
|---|---|
| Open document / project | Ctrl+O / Ctrl+Shift+O |
| Previous / next page | Page Up / Page Down (Mac laptops: Fn+↑ / Fn+↓) |
| Go to page | Ctrl+G |
| Transcribe current page / page range | Ctrl+T / Ctrl+Shift+T |
| Save | Ctrl+S |
| Mark selected line verified | Ctrl+Shift+V |
| Next uncertain line | Ctrl+Shift+N (also F6) |
| Move selected line up / down in reading order | Alt+↑ / Alt+↓ (macOS: ⌥↑ / ⌥↓) |
| Tag selected text | Ctrl+Shift+G |
| Superscript / subscript | Ctrl+. / Ctrl+, (also Ctrl+Shift+= / Ctrl+=) |
| Clear text formatting | Ctrl+Shift+Space (Windows also Ctrl+Space) |
| Zoom in / out / fit page | Ctrl++ / Ctrl+- / Ctrl+0 |

The period, comma, and letter keys sit in the same place on German and English keyboards, so these
shortcuts need no extra Shift or AltGr on either layout.
