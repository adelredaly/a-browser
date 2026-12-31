/* A Browser Pages actor, main-process half: answers each page's questions from ABrowserPages.sys.mjs. */
const { ABrowserMods } = ChromeUtils.importESModule("resource:///modules/ABrowserMods.sys.mjs");
const { ABrowserPages } = ChromeUtils.importESModule("resource:///modules/ABrowserPages.sys.mjs");

export class ABrowserPagesParent extends JSWindowActorParent {
  actorCreated() { ABrowserPages.track(this); }
  didDestroy() { ABrowserPages.untrack(this); }
  // A mod that is a whole look (replaces) takes the place of A Browser's own theme for that site; any other mod goes on top.
  async #init(href) {
    const mod = await ABrowserMods.forPage(href);
    const base = mod?.replaces ? { mode: "off" } : await ABrowserPages.initFor(href);
    return mod ? { ...base, mod: mod.css } : base;
  }
  receiveMessage(msg) {
    switch (msg.name) {
      case "Pages:Init": return this.#init(msg.data.href);
      case "Pages:Fetch": return ABrowserPages.fetchBytes(msg.data.url);
    }
    return undefined;
  }
}
