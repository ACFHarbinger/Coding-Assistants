# Crawl screen (`desk/screens/crawl/`) — #230

Native port of `dashboard/src/screens/Crawl.tsx`: Qt-free `crawl_core`
(route payloads/parsing/formatting) with ctest coverage, plus a Qt 6
`CrawlWidget` + `CrawlScreen` registration and an offscreen GUI smoke.
Builds standalone or via the top-level `desk/CMakeLists.txt`
(`just desk-build` / `just desk-test`).
