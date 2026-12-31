# Attribution and scope

JK Cross Server is new server integration work directed by Andrei and implemented by Lilitari, with parallel collaborators for the native engine, browser transport, and original retail runtime. These are contribution credits, not a claim to ownership of the original games or third-party code.

The native core derives from OpenJKDF2, including the OpenJKDF2-MotS-Fixes work, now OpenJedaii, credited to Andrei Kiralv/Darkahn and Coda Lilitari. From Adjoin Arena 0.7.5 and JK Cross Server 0.5.0-dev the native server and the GNS bot clients are built from upstream `shinyquagsire23/OpenJKDF2` at `b724b7f5`; earlier releases were built from the OpenJKDF2-MotS-Fixes fork at `74e4657c`. The JK Zone client is built from the fork; its JK Zone protocol, netcodes, transfers and Hit what you see rules are tristamus' 0BSD work in jkdf2mp, as the fork records. The browser protocol and client are by Tristamus and other OpenJKDF2/JKDF2Web contributors. The Python asset adapter implements the existing maps.js/mods.js transfer, reference and fingerprint formats from the pinned published client source; the client is fetched separately without modification. Their existing author and license notices remain applicable.

The original Jedi Knight and Mysteries of the Sith game content and executables remain the property of their respective owners. Microsoft DirectPlay is an external runtime dependency of the earlier Windows bridge only. No license to those materials is granted by this project. The release excludes commercial game archives, retail executables, ISOs, and Microsoft runtime binaries.

The packaged retail bridge contains [OpenDPlay](https://github.com/CodaLilitari/OpenDPlay), under the Apache License 2.0 with its attribution addendum. Its [license](directplay/opendplay/LICENSE), [addendum](directplay/opendplay/LICENSE-ADDENDUM.md) and [notice](directplay/opendplay/NOTICE) are included.

New Python supervisor and transport-adapter code, original DirectPlay gateway code, and original build/test scripts are provided under the MIT license below unless an individual file specifies otherwise. Engine patches are governed by the engine's existing license. Bundled third-party libraries retain their own licenses; see native notices and licenses/.

The native competitive bot builds on Red's tactics and stock JK control. See [stock v171](native/v171-stock-build.json) and [JKZone v180](native/jkzone-openjedaii-v180-build.json) for the sources, patches, binary hashes and relink bundles. The earlier [0.6.1](native/competitive-stock-build.json) and [v170](native/jkzone-mots-fixes-v170-build.json) receipts remain historical. Each relink bundle contains application objects, libsmacker source and license, and a relink script. Extract it in an external directory on Linux amd64 and run python3 relink.py after changing the library. The engine and libraries retain their [notices](licenses/native/LICENSE.md).

The JKZone client bundles [libdatachannel](https://github.com/paullouisageneau/libdatachannel/tree/bdd115e4f8f303591cb8d1932efed4375036a112) and uses [Mbed TLS](https://github.com/Mbed-TLS/mbedtls/tree/82e69999f91126589a28b70dd75b69fbcabe2711). The linked revisions and pinned submodules provide the corresponding unmodified library sources. See the [libdatachannel license](licenses/native/lib/libdatachannel/LICENSE), its [dependency notices](licenses/native/lib/libdatachannel/deps/) and the [Mbed TLS license](licenses/native/lib/mbedtls/LICENSE).

The optional current JKWeb bot runtime uses a patched source build of Tristamus's
OpenJKDF2 `web-mp` branch. Its provenance is in `web_bots/BUILD.json`, with the
corresponding patch, application object files and libsmacker relink source in
`web_bots/`. Its upstream relay is fetched separately at a verified commit;
this repository does not relicense that author's relay. No private character
archive or original game asset is included in the bot runtime.

The bots can play in rooms that run third-party mods, including Saber Battle X
by ShadowX with the SBX Dual Sabers add-on. No mod is included in this
repository or its releases. Each mod's authors keep their credits and terms.
