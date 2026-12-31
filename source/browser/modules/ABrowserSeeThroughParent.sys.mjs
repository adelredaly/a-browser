/* Parent side of the See-through actor. It only exists so the browser can send the page a message
   ("the setting changed") with getActor("ABrowserSeeThrough").sendAsyncMessage(...). It receives nothing. */
export class ABrowserSeeThroughParent extends JSWindowActorParent {}
