import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup, NavigableString

SKIP_TAGS = {"script", "style", "code", "pre", "svg", "math", "[document]"}


def should_translate(text):
    """Check if a text string is worth translating."""
    stripped = text.strip()
    if not stripped:
        return False
    if len(stripped) < 2:
        return False
    # Skip pure numbers / punctuation
    if not any(c.isalpha() for c in stripped):
        return False
    # Skip text that is already predominantly Chinese
    alpha_chars = [c for c in stripped if c.isalpha()]
    if alpha_chars and all("\u4e00" <= c <= "\u9fff" for c in alpha_chars):
        return False
    return True


def translate_html(html_content, translator_engine, batch_size=32, batch_progress_callback=None):
    """Translate all visible text in an HTML document while preserving structure."""
    soup = BeautifulSoup(html_content, "html.parser")

    # Collect translatable text nodes
    text_nodes = []
    for element in soup.descendants:
        if isinstance(element, NavigableString):
            if element.parent and element.parent.name in SKIP_TAGS:
                continue
            if should_translate(str(element)):
                text_nodes.append(element)

    if not text_nodes:
        return html_content

    original_texts = [str(node).strip() for node in text_nodes]

    # Batch translate with sub-chapter progress
    translations = translator_engine.translate_texts(
        original_texts, batch_size=batch_size,
        progress_callback=batch_progress_callback,
    )

    # Apply translations, preserving surrounding whitespace
    for node, translated in zip(text_nodes, translations):
        original = str(node)
        leading_ws = original[: len(original) - len(original.lstrip())]
        trailing_ws = original[len(original.rstrip()) :]
        node.replace_with(NavigableString(leading_ws + translated + trailing_ws))

    return str(soup)


def translate_toc(book, translator_engine):
    """Recursively translate table-of-contents titles."""

    def _process(items):
        new_items = []
        for item in items:
            if isinstance(item, epub.Link):
                if item.title and should_translate(item.title):
                    translated = translator_engine.translate_texts([item.title])[0]
                    new_items.append(epub.Link(item.href, translated, item.uid))
                else:
                    new_items.append(item)
            elif isinstance(item, tuple) and len(item) == 2:
                section, children = item
                if isinstance(section, epub.Section):
                    if section.title and should_translate(section.title):
                        translated = translator_engine.translate_texts(
                            [section.title]
                        )[0]
                        new_section = epub.Section(translated)
                    else:
                        new_section = section
                    new_items.append((new_section, _process(children)))
                else:
                    new_items.append(item)
            else:
                new_items.append(item)
        return new_items

    if book.toc:
        book.toc = _process(book.toc)


def process_epub(
    input_path, output_path, translator_engine, model_type="marian",
    progress_callback=None,
):
    """
    Main entry point: translate an entire EPUB file.

    progress_callback(current, total, message) is called to report progress.
    """
    if progress_callback:
        progress_callback(0, 100, "正在加载翻译模型...")
    translator_engine.load_model(model_type)

    if progress_callback:
        progress_callback(5, 100, "正在读取 EPUB 文件...")
    book = epub.read_epub(input_path)

    items = list(book.get_items_of_type(ebooklib.ITEM_DOCUMENT))
    total_items = len(items)

    if total_items == 0:
        epub.write_epub(output_path, book)
        if progress_callback:
            progress_callback(100, 100, "翻译完成！（书中没有可翻译内容）")
        return

    for idx, item in enumerate(items):
        chapter_num = idx + 1

        def make_batch_cb(ch_idx):
            """Create a per-chapter batch-level progress callback."""
            def _cb(batch_done, batch_total):
                base = 10 + int(80 * ch_idx / total_items)
                span = int(80 / total_items)
                inner = int(span * batch_done / max(batch_total, 1))
                pct = min(base + inner, 90)
                if progress_callback:
                    progress_callback(
                        pct, 100,
                        f"正在翻译第 {ch_idx + 1}/{total_items} 章  "
                        f"(批次 {batch_done}/{batch_total})",
                    )
            return _cb

        if progress_callback:
            pct = 10 + int(80 * idx / total_items)
            progress_callback(
                pct, 100, f"正在翻译第 {chapter_num}/{total_items} 章..."
            )

        try:
            content = item.get_content().decode("utf-8")
        except UnicodeDecodeError:
            content = item.get_content().decode("utf-8", errors="ignore")

        translated_content = translate_html(
            content, translator_engine, batch_size=32,
            batch_progress_callback=make_batch_cb(idx),
        )
        item.set_content(translated_content.encode("utf-8"))

    if progress_callback:
        progress_callback(92, 100, "正在翻译目录...")
    translate_toc(book, translator_engine)

    if progress_callback:
        progress_callback(96, 100, "正在写入翻译后的 EPUB...")
    epub.write_epub(output_path, book)

    if progress_callback:
        progress_callback(100, 100, "翻译完成！")
