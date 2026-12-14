export type PatreonLang = "bg" | "en";
export const patreonUrl = "https://www.patreon.com/432chamberorchestra";
export const patreonCopy = (lang: PatreonLang) => lang === "bg" ? { title: "Присъединете се към нас в Patreon", detail: "Безплатно членство или месечна подкрепа" } : { title: "Join us on Patreon", detail: "Free membership or monthly support" };
export function patreonInvitation(lang: PatreonLang, variant: "hero" | "body" | "footer" = "body", light = false) {
  const { title, detail } = patreonCopy(lang);
  return '<a '+(variant === "footer" ? "" : 'id="patreon" ')+'class="patreon-invite patreon-invite--'+variant+(light ? " patreon-invite--light" : "")+'" href="'+patreonUrl+'"><img class="patreon-invite__mark" src="/brand/patreon-mark-'+(light ? "black" : "white")+'.svg" width="36" height="40" alt="" aria-hidden="true" decoding="async"><span class="patreon-invite__copy"><span class="patreon-invite__title">'+title+'</span><span class="patreon-invite__detail">'+detail+'</span></span><svg class="patreon-invite__arrow" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M7 17 17 7M7 7h10v10"/></svg></a>';
}
