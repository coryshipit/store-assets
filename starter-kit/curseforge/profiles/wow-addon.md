# WoW addon profile

Sources checked 2026-12-31:

- [CurseForge file processor errors](https://support.curseforge.com/support/solutions/articles/9000210425-curseforge-file-processor-rejections-and-how-to-solve-them): the WoW addon processor describes ZIP input, root-level files and at least one root folder with a case-sensitive matching TOC. It describes these structural problems as under review; this is not a guarantee of approval.
- [CurseForge known issues](https://support.curseforge.com/support/solutions/articles/9000196615-known-issues): troubleshooting recommends a single root folder named for its TOC.
- [CurseForge multi-TOC guidance](https://support.curseforge.com/support/solutions/articles/9000209856-multi-toc-for-world-of-warcraft-addons): TOC files and interface numbers relate to game flavors; file-page tags must be set separately.

This first profile deliberately supports one root folder named for the addon, no root-level files, and `<Name>/<Name>.toc` with matching case. Compare that TOC's `Version` to the intended release version as a local workflow requirement; do not attribute that equality requirement to CurseForge. Multi-folder and multi-TOC-only packages need a separately researched profile and must not be silently rejected as universally invalid on CurseForge.

Record separators as observed. The MessageRadar pilot reports one successful backslash-containing ZIP; this alone does not establish universal acceptance. A local ZIP inspection cannot establish actual processor result or public availability.
