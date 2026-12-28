/** Texte de partage aligné bot (sans lien http / @ pour anti-modération Telegram). */
export const VIRAL_SHARE_TEXT =
  "Je viens de découvrir un bot telegram qui offre des fichiers orange illimité de 4 jours Gratuits\n" +
  "\n" +
  "Comment y accéder : \n" +
  "va dans la barre de recherche telegram et tape vpn_files_generator_bot \n" +
  "choisi le premier résultat\n" +
  "démarre le robot et génère ton fichier.";

export function telegramShareUrl(text: string = VIRAL_SHARE_TEXT): string {
  return `https://t.me/share/url?text=${encodeURIComponent(text)}`;
}
