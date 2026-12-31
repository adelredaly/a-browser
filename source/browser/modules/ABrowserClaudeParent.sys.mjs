/* Claude in A Browser, parent side of the page actor: ABrowserClaude.sys.mjs talks to pages through it (sendQuery). Pages
 * never send anything on their own. */
export class ABrowserClaudeParent extends JSWindowActorParent {}
