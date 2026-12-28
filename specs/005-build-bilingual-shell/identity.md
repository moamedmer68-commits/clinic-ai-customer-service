# CareDesk identity study

The wordmark accompanies a one-colour doorway. The short horizontal line at the opening suggests an appointment tick and carries into the timeline. The upright shape and tick stay in place when the wordmark and header direction change.

|Use|Design|
|---|---|
|English navigation|Doorway and CareDesk, with a single accessible brand name.|
|Arabic navigation|Doorway and كير دِسك, with Arabic language and text isolation. Owner proofreading remains part of prototype review.|
|Small icon|Doorway alone with the locale-specific brand name available to assistive technology. The 48-unit view box has a four-unit stroke with rounded joins.|
|Single colour|White on Nile green in navigation. The source has one foreground stroke and no background.|
|Unpictured doctor or patient|Initials in the script of the visible name. The name provides the accessible text.|

The mark uses one level of line weight and a gap at the doorway. It avoids shield, stamp and credential shapes. The same emblem appears in both languages. [Vector source](../../frontend/src/ui/brand/Mark.svg)

The fixture self-hosts the IBM Plex Sans Arabic Arabic subset for weights 400, 600 and 700 with font swapping. The files from Fontsource 5.3.0 total 132,816 bytes and ship with their OFL text. The browser selects them for matching Arabic code points. The Latin stack prefers a locally installed Inter, followed by Segoe UI and Arial. Local browser evidence should capture the loaded font weights and test fallback wrapping with Arabic diacritics and mixed names before typography acceptance. [Font license](../../frontend/src/ui/fonts/OFL-IBM-Plex-Sans-Arabic.txt)
