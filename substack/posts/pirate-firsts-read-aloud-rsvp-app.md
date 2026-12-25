# PIRATE FIRST’S READ ALOUD RSVP APP DEV PATH

*How a broken computer, an Android phone, two AIs and a pile of ZIPs forged a prototype for sovereign reading*

Date: 2026-08-22

Canonical Substack URL: [https://mxtm.substack.com/p/pirate-firsts-read-aloud-rsvp-app](https://mxtm.substack.com/p/pirate-firsts-read-aloud-rsvp-app)

Type: podcast

Word count: 1907

Cover image (full-resolution original):

![Cover of PIRATE FIRST’S READ ALOUD RSVP APP DEV PATH](../images/pirate-firsts-read-aloud-rsvp-app.png)

Matched YouTube audio/video: [PIRATE FIRST’S READ ALOUD RSVP APP DEV PATH](https://www.youtube.com/watch?v=Qr-n2pAUJkA)

Also on YouTube: [PIRATE FIRST’S READ ALOUD RSVP APP DEV PATH](https://www.youtube.com/watch?v=hDBfutHGYuk)

Substack audio backup: [https://api.substack.com/api/v1/audio/upload/20646791-2473-4cda-89cd-917ad457241c/src](https://api.substack.com/api/v1/audio/upload/20646791-2473-4cda-89cd-917ad457241c/src) (duration 23:00)

## Images in this post (originals on Substack)

![](https://substack-post-media.s3.amazonaws.com/public/images/b301294c-e532-421e-b6ee-eb5b684d9961_1536x1024.png)

## Text

An AI collaboration honestly documented: Go gave me the working room to do the archaeology; when its limits became a bottleneck, Claude’s free tier helped salvage the project by inspecting the repository and recovering the more evolved source path.

Google says its verification system is a security measure and currently says sideloading remains possible; F-Droid argues that centralized developer verification threatens independent distribution

There is a strange way to build software.

You lose access to your computer.

You have an Android phone.

Your project is buried inside ZIP archives on GitHub.

Your memory for which version was actually working is, shall we say, not a RAID array.

And nevertheless, you keep going.

That is how the Pirate First Sovereign Reader is being built.

Not in a corporate development lab.

Not behind a product manager.

Not with a million-dollar budget.

From a phone.

With AI assistance, open-source components, Android’s own speech engine, GitHub Actions, a lot of instinct — and an unreasonable refusal to give up.

And eventually:

F-Droid.

Freeware.

For everyone.

## FIRST: IT READS ALOUD

This is the part I don’t want buried beneath the engineering story.

Pirate First Reader reads text aloud.

You can feed it a newsletter, article, chapter, dispatch, essay or other text and have the Android device speak it through its available text-to-speech voices.

But it doesn’t simply turn the screen into an audiobook player.

It combines text-to-speech with RSVP — Rapid Serial Visual Presentation.

Words appear sequentially at a controlled focal point while the device can simultaneously speak them.

The ambition is simple:

#### Your eyes see the word.

#### Your ears hear the word.

#### The machine keeps them synchronized.

That creates an entirely different reading experience.

You aren’t dragging your eyes across enormous blocks of text.

You aren’t necessarily staring at a conventional page.

The reader becomes more like an instrument.

A word.

A voice.

A rhythm.

Then the next word.

And the next.

## WHY BUILD ANOTHER READER?

Because reading is one of the most important interfaces civilization has ever invented.

And yet most digital reading software assumes that everyone reads the same way.

They don’t.

Some people read visually.

Some listen.

Some alternate between the two.

Some comprehend better when auditory and visual information reinforce each other.

Some want to consume long-form writing while walking.

Some want to listen to newsletters.

Some want to slow down.

Some want to accelerate.

Some simply want a reading tool that isn’t trying to sell them something every thirty seconds.

Pirate First Reader is an experiment in giving the reader control over the temporal dimension of reading.

Not merely:

>

*What are you reading?*

But:

>

At what rhythm do you want language to arrive?

## THE WORD IS NOT A UNIT OF EQUAL WEIGHT

This is where the project becomes technically interesting.

A conventional speed setting might effectively say:

500 words per minute.

But language doesn’t actually behave like that.

I

and

antidisestablishmentarianism

are both technically one word.

They are not remotely equivalent perceptual objects.

Punctuation changes things too.

A period deserves a breath.

A comma may deserve a smaller pause.

A long word may need additional visual dwell time.

And syllabic complexity matters.

The latest repository source actually turned out to contain a more evolved, syllable-based timing model than the APK we had initially been treating as our baseline.

That was an important discovery.

It meant we couldn’t simply take the proposed V6.6 algorithm and paste it over the existing implementation.

We had to stop.

Compare.

Understand.

Preserve what was already better.

Then modify only what actually needed modification.

That is where the project stands now.

## THE FOUR V6.6 PROBLEMS

The current V6.6 work revolves around four areas.

#### 1. Linguistic timing

Make the dwell time respond intelligently to word complexity rather than simply applying a crude linear length penalty.

#### 2. Word mapping

Create an explicit character-to-word map so Android’s speech engine can tell the visual RSVP engine exactly which word is being spoken.

#### 3. Native speech synchronization

Use Android TTS callbacks to keep the visual word and spoken word synchronized.

#### 4. Browser-mode synchronization

Replace a crude flat timing interval with word-specific timing so the visual engine doesn’t revert to mechanical metronome behavior when using a browser speech path.

The important discovery is that some of this functionality is already more sophisticated in the repository than it was in the APK.

So we’re not rebuilding V6.6 from scratch.

We’re performing controlled surgery.

## THE AI DEVELOPMENT STORY

There is another reason this project interests me.

I am not pretending that I wrote all of this code manually.

I didn’t.

And I don’t think pretending otherwise makes software more sovereign.

I am using AI as part of the development process.

In this case, ChatGPT Go has been the principal collaborator during the build process: helping reason through Android architecture, WebView/TTS integration, GitHub Actions, debugging, version recovery and the increasingly Byzantine relationship between ZIP archives and source files.

But there are limits.

Literally.

At one point the available AI working capacity became a bottleneck.

The project was not finished.

The computer was unavailable.

The phone was the development workstation.

And the source history had become difficult to reconstruct manually.

So another AI entered the picture:

Claude.

The free tier turned out to be unexpectedly useful.

Claude was able to inspect the now-public GitHub repository, discover that the repository was actually storing complete project ZIPs, identify that there were already two V6.6 archives, download and inspect the source, and — most importantly — discover that the repository contained a more evolved wordDelay() implementation than the APK we had been using as our presumed baseline.

That changed everything.

Instead of blindly patching the wrong version, Claude stopped and began comparing the actual source.

That is what I mean by salvage.

The project didn’t require one AI to be perfect.

It required the tools to remain useful when one path hit a wall.

## THE SOFTWARE IS BEING BUILT FOR PEOPLE, NOT A STORE

The eventual destination is important.

Pirate First Reader is intended to become freeware and open-source software distributed through F-Droid.

F-Droid is particularly appropriate because its model is fundamentally different from the dominant commercial app-store paradigm.

It exists specifically to distribute free and open-source Android applications.

And that matters because Android itself is entering a new phase.

## THE F-DROID QUESTION

Google is introducing Android Developer Verification.

Google describes it as an additional security layer designed to make it harder for bad actors to distribute harmful applications. Its current timeline says the first enforcement phase begins September 30, 2026, in Brazil, Indonesia, Singapore and Thailand, with a global expansion planned for 2027. Google also says it will provide an advanced flow for power users and that sideloading remains possible.

F-Droid sees the matter very differently.

Its position is that centralized developer verification could fundamentally undermine Android’s tradition of independent software distribution — particularly for repositories such as F-Droid that operate outside Google’s commercial ecosystem. F-Droid has explicitly called the policy a threat to free-software distribution.

That disagreement is not trivial.

It is ultimately a question of who gets to authorize software.

Google says:

security.

F-Droid asks:

authority.

Pirate First asks:

#### Can we have both security AND sovereignty?

I think we should.

## THE BEAUTIFUL IRONY

We are building a reader whose purpose is to make information more accessible.

It reads aloud.

It can display language at controlled speed.

It can potentially make long-form writing easier to consume.

It is designed to be free.

And we want it distributed through an ecosystem whose entire purpose is to preserve the freedom to install software.

That makes F-Droid more than a convenient app store for this project.

It becomes part of the philosophy.

## NO SUBSCRIPTION. NO AD MACHINE. NO EMPIRE.

The goal is not to turn Pirate First Reader into another platform.

There is no grand plan to capture your attention and sell it.

No:

“Premium reading speed unlocked!”

No:

“Subscribe to continue listening.”

No:

“Your reading history has been optimized for advertisers.”

The dream is much smaller.

And therefore, perhaps, much more radical.

#### Build the tool.

#### Give it away.

#### Publish the source.

#### Let people inspect it.

#### Let people fork it.

#### Let someone else improve it.

## THE READER IS ALSO A PROTOTYPE FOR SOMETHING BIGGER

The Sovereign Reader is deliberately modest.

But its architecture points toward a broader idea.

What if personal software could become small, portable, inspectable infrastructure rather than another cloud dependency?

What if your reading machine didn’t need a corporate account?

What if your texts didn’t need to pass through a centralized platform?

What if the voice came from the device in your hand?

What if the reading algorithm belonged to everyone?

What if an author could distribute a document and a reader could simply read it?

No gatekeeper required.

## THE COMPUTER CAN WAIT

The funny part is that the project has actually taught us something about resilience.

The computer is currently unavailable.

So the phone became the workstation.

The repository was confusing.

So we opened it.

The ZIP archives were multiplying.

So we stopped guessing.

The APK was not the same as the latest source.

So we discovered the difference.

ChatGPT hit a working limit.

Claude’s free tier picked up the investigation.

The project survived because the development process itself was distributed.

That may be the most Pirate First thing about it.

## NEXT STOP: F-DROID

There is still work to do.

The current source needs to be compared carefully.

The minimum safe V6.6 changes need to be identified.

The Android build needs to succeed.

The APK needs to be tested on an actual phone.

The voice synchronization needs to behave.

Landscape mode needs to work.

The RSVP timing needs to feel right.

And eventually the project needs to meet F-Droid’s packaging and review requirements.

But the destination is now clear.

#### Pirate First Sovereign ReaderA free reader.A reader that reads aloud.A reader that respects the rhythm of language.A reader built with AI assistance but not dependent upon one AI.A reader intended to remain free.A reader intended to belong to its users.

And perhaps, in a world increasingly obsessed with controlling distribution, that is a sufficiently pirate-like ambition.

### PIRATE FIRST

#### *Read faster. Listen deeper. Own the machine.*

The Sovereign Reader — V6.6

*Freeware / open-source destination: F-Droid.Development assisted by ChatGPT Go and Claude.Built from an Android phone while the computer is away.*

The machine is small.
The principle is not.

Subscribe now

Substack Note

🏴‍☠️📖🔊 The Read Aloud RSVP App is coming.

One word at a time.
Your phone reads it aloud.
You see it. You hear it. You follow it.

Built on a busted-computer / phone-as-workshop workflow, with ChatGPT Go helping along the way—and Claude’s free tier stepping in when the build hit a wall.

The destination: freeware + open source + F-Droid.

A tiny reader. A big principle: reading should belong to the reader.

#ReadAloud #RSVP #PirateFirst #OpenSource #Freeware #FDroid #Android #TextToSpeech #Accessibility #IndieDev #AIassisted #DigitalSovereignty #FreeSoftware #OpenAndroid #Privacy #Reading #Audiobook #TechForGood

X post

🏴‍☠️📖🔊 Building the Read Aloud RSVP App: one word at a time, read aloud by your phone. Built from a phone while the computer is down—with ChatGPT Go + Claude’s free tier helping salvage the voyage. ⚓ Destination: FREE + OPEN SOURCE + F-Droid. #RSVPReadAloud #PirateFirst #FDroid #OpenSource #Freeware #Android #TTS #Accessibility #Privacy #IndieDev #AI #FreeSoftware #DigitalSovereignty #OpenAndroid
