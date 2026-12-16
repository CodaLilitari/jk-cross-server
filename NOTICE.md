# Attribution and scope

JK Cross Server is new server integration work directed by Andrei and implemented by Lilitari, with parallel collaborators for the native engine, browser transport, and original retail runtime. These are contribution credits, not a claim to ownership of the original games or third-party code.

The native core derives from OpenJKDF2, including the OpenJKDF2-MotS-Fixes work credited to Andrei Kiralv/Darkahn and Coda Lilitari. From Adjoin Arena 0.7.5 and JK Cross Server 0.5.0-dev the native server and competitive bot clients are built from upstream `shinyquagsire23/OpenJKDF2` at `b724b7f5`; earlier releases were built from the OpenJKDF2-MotS-Fixes fork at `74e4657c`. The native JK Zone bots are built from OpenJKDF2-MotS-Fixes at `e14bd394` with `native/candidate/bot-jkzone-mots-fixes-v170.patch`; their JK Zone protocol, netcodes, transfers and Hit what you see rules are tristamus' 0BSD work in jkdf2mp, as the fork records. The browser protocol and client are by Tristamus and other OpenJKDF2/JKDF2Web contributors. The Python asset adapter implements the existing maps.js/mods.js transfer, reference and fingerprint formats from the pinned published client source; the client is fetched separately without modification. Their existing author and license notices remain applicable.

The original Jedi Knight and Mysteries of the Sith game content and executables remain the property of their respective owners. Microsoft DirectPlay is an external runtime dependency. No license to those materials is granted by this project. The release excludes commercial game archives, retail executables, ISOs, and Microsoft runtime binaries.

New Python supervisor and transport-adapter code, original DirectPlay gateway code, and original build/test scripts are provided under the MIT license below unless an individual file specifies otherwise. Engine patches are governed by the engine's existing license. Bundled third-party libraries retain their own licenses; see native notices and licenses/.

The ordinary native competitive bot builds on Red's full tactics and the stock JK control path. The packaged client is Candidate v170; its [build receipt](native/v170-stock-build.json) pins the patch, the rebuilt objects, the executable, the GNS library and the [relink bundle](native/competitive-relink-linux-x86_64.tar.gz). The [0.6.1 receipt](native/competitive-stock-build.json) is kept for the earlier client, and [native/jkzone-mots-fixes-v170-build.json](native/jkzone-mots-fixes-v170-build.json) records the optional source-built native `-headless` JKZone bot patch against `CodaLilitari/OpenJKDF2-MotS-Fixes`. The bundle contains the application objects, the libsmacker source and license, and a relink script. Extract it in an external directory on Linux amd64 and run `python3 relink.py` there after changing the library. The upstream engine and bundled libraries retain their existing [notices](licenses/native/LICENSE.md).

The optional current JKWeb bot runtime uses a patched source build of Tristamus's
OpenJKDF2 `web-mp` branch. Its provenance is in `web_bots/BUILD.json`, with the
corresponding patch, application object files and libsmacker relink source in
`web_bots/`. Its upstream relay is fetched separately at a verified commit;
this repository does not relicense that author's relay. No private character
archive or original game asset is included in the bot runtime.

The bots can play in rooms that run third-party mods, including Saber Battle X
by ShadowX with the SBX Dual Sabers add-on. No mod is included in this
repository or its releases. Each mod's authors keep their credits and terms.
