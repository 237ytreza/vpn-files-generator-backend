"""
Snippet à intégrer dans app/bot/reply.py (fonction send_text ou équivalent).

Cherche l'endroit où reply_markup est passé à reply_text / reply_html
et ajoute le bouton Orange.
"""

# --- imports en tête de reply.py ---
# from app.bot.orange import orange_keyboard, merge_reply_markup

# --- dans send_text, avant l'envoi ---
# example:
#
# def _with_orange(reply_markup=None):
#     kb = orange_keyboard()
#     if reply_markup is None:
#         return kb
#     return merge_reply_markup(reply_markup, kb)
#
# await message.reply_text(text, reply_markup=_with_orange(reply_markup), ...)
