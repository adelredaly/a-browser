/* A Browser typing sounds, the browser half: hands the page's "a key of this kind" to the window that shows the page,
   which plays the sound (a-browser-typing.js, ABrowserTyping.play). Only { kind, up } ever arrives here. */
const KINDS = new Set(["key", "space", "enter", "back"]);

export class ABrowserTypingParent extends JSWindowActorParent {
  receiveMessage(msg) {
    if (msg.name === "ABrowser:ReopenTab") {
      // At most once a second, whatever a page sends.
      const now = Date.now();
      if (now - (ABrowserTypingParent.lastReopen || 0) < 1000) return;
      ABrowserTypingParent.lastReopen = now;
      const win = this.browsingContext?.topChromeWindow;
      try { win?.SessionWindowUI?.undoCloseTab(win); } catch (e) {}
      return;
    }
    if (msg.name !== "ABrowser:Type") return;
    const { kind, up } = msg.data || {};
    if (!KINDS.has(kind)) return;
    this.browsingContext?.topChromeWindow?.ABrowserTyping?.play(kind, !!up);
  }
}
