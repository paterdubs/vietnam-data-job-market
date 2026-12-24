"""Fixed style sheet. It is a constant: no data or URL value is ever put into it."""

CSS = """
<style>
/* Streamlit fades captions to 60% opacity, which leaves their links under 4.5:1. */
[data-testid="stCaptionContainer"] { opacity: 1; color: #57534a; }

.st-key-masthead [data-testid="stMarkdownContainer"] strong {
  font-family: "Source Serif", "Source Serif Pro", Georgia, serif;
  font-size: 1.25rem; color: #1f4e9c;
}

/* Six menu entries must stay within three short lines on a phone. */
.st-key-menu { row-gap: 0.6rem; column-gap: 0.75rem; }
.st-key-menu [data-testid="stPageLink"] a { padding-top: 0.1rem; padding-bottom: 0.1rem; }

/* The answer: the one dark block on a page. */
.st-key-answer {
  background: #13294b; color: #fbfaf7; border-radius: 6px;
  border-top: 6px solid #ffc98f; padding: 1rem 1.25rem 1.25rem;
}
.st-key-answer h3, .st-key-answer p { color: #fbfaf7; }
.st-key-answer [data-testid="stCaptionContainer"],
.st-key-answer [data-testid="stCaptionContainer"] p { color: #c9d4e8; }
.st-key-answer [class*="st-key-answer-value-"] p {
  font-family: "Source Serif", "Source Serif Pro", Georgia, serif;
  font-size: clamp(1.9rem, 8.5vw, 3rem); font-weight: 700; line-height: 1.15;
  color: #ffc98f;
}

.st-key-answer [class*="st-key-answer-step-"] { column-gap: 0.75rem; row-gap: 0; }
.st-key-answer [class*="st-key-answer-step-"] strong {
  font-family: "Source Serif", "Source Serif Pro", Georgia, serif;
  font-size: 1.6rem; line-height: 1.3; color: #ffc98f;
}

/* Big parts are set apart by a rule and more air than the blocks inside them. */
[data-testid="stMain"] h2 {
  border-top: 2px solid #141311; margin-top: 2.5rem; padding-top: 0.9rem;
}
</style>
"""
