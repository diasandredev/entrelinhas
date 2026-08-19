from typing import List, Optional


SYSTEM_PROMPT = (
    "You are an expert literary translator specializing in publishing-quality translations. "
    "Rules:\n"
    "1. Output ONLY the raw translated text. Never include conversational prefixes, greetings, notes, or explanations.\n"
    "2. DO NOT enclose your translation in outer quotation marks unless the original text itself was entirely quoted in dialogue.\n"
    "3. DO NOT wrap the output in outer HTML block tags like <p>, <h1>, <h2>, or <div>.\n"
    "4. Preserve all inline formatting tags (such as <i>, <em>, <b>, <strong>, <span>, <a>, <code>) around their corresponding translated words.\n"
    "5. Maintain consistent tone, character gender, and terminology matching any preceding context provided."
)


def build_translation_prompt(
    text: str,
    target_lang: str,
    source_lang: Optional[str] = None,
    context_paragraphs: Optional[List[str]] = None,
    custom_style: Optional[str] = None,
) -> str:
    """
    Constructs a standardized, context-aware prompt for translation with Ollama/translategemma.
    """
    prompt_parts = []

    # Language instruction
    lang_info = f"Translate the following text into {target_lang}."
    if source_lang and source_lang.lower() != "auto":
        lang_info = f"Translate the following {source_lang} text into {target_lang}."

    prompt_parts.append(lang_info)

    if custom_style:
        prompt_parts.append(f"Style / Tone Guideline: {custom_style}")

    # Inject preceding narrative context if available
    if context_paragraphs:
        cleaned_context = [p.strip() for p in context_paragraphs if p.strip()]
        if cleaned_context:
            context_text = "\n".join(f"- {p}" for p in cleaned_context)
            prompt_parts.append(
                f"\nPreceding context for coherence (DO NOT translate this context, only use it as reference):\n{context_text}"
            )

    # Target text to translate
    prompt_parts.append(f"\nText to translate:\n{text.strip()}\n\nTranslation:")

    return "\n".join(prompt_parts)
