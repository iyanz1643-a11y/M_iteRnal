# 바깥에서 가져온 스킬

2026년 12월 15일에 대표님 지시로 넣었다. 넣기 전에 총괄이 지시문과 스크립트를 읽어 확인했다. 스크립트는 파이썬 표준 라이브러리만 쓰고 바깥 서버를 부르지 않는다.

| 스킬 | 출처 | 가져온 판 | 라이선스 | 쓰는 곳 |
| --- | --- | --- | --- | --- |
| `stop-slop-ko` | github.com/leeandev/stop-slop-ko | a6b0884, 12월 10일 | MIT | 한국어 문서와 화면 문구에서 줄표, 가운뎃점 나열, 번역투를 찾는다 |
| `ui-ux-pro-max` | github.com/nextlevelbuilder/ui-ux-pro-max-skill | 8b1c526, 12월 15일 | MIT | 화면을 만들거나 고칠 때 접근성, 누르는 칸, 배치를 점검한다 |
| `claude-md-improver` | github.com/anthropics/claude-plugins-official 의 claude-md-management | 13c93bd, 12월 14일 | Apache-2.0 | `CLAUDE.md` 를 점검한다 |

## 이 저장소에서 쓰는 규칙

1. **기준은 이 저장소의 문서다.** 화면은 `docs/12_디자인.md`, 말투는 `CLAUDE.md` 의 글과 화면의 말투가 먼저다. 스킬의 권고가 다르면 문서를 따른다.
2. **스킬 파일은 고치지 않는다.** 새 판을 받을 때는 폴더를 통째로 바꾸고 이 표의 판과 날짜를 고친다. 바꾸기 전에 지시문과 스크립트를 다시 읽는다.
3. **실제 자료에 돌리지 않는다.** 문체 점검은 문서와 화면 문구에만 쓴다. `data/` 아래 파일에는 돌리지 않는다.
4. **`ui-ux-pro-max` 의 `--persist` 로 디자인 기준 파일을 새로 만들지 않는다.** 기준 파일은 `docs/12_디자인.md` 하나다.
5. **`claude-md-improver` 가 `CLAUDE.md` 를 고칠 때는 docs-keeper 의 규칙을 따른다.** 같은 사실을 두 곳에 적지 않는다.

6. **문체 점검의 조사 앞 공백 경고는 이 저장소에서 넘긴다.** 이 저장소의 문서는 코드와 식별자 뒤의 조사를 띄어 쓴다. 그래서 `PARTICLE_SPACE` 경고가 문서마다 수십 건 나온다. 12월 15일에 문서 다섯 개를 돌렸을 때 그 밖의 경고는 `docs/10` 의 번역투 한 건뿐이었다. 띄어 쓰는 관례를 바꿀지는 정하지 않았다.

## 빼고 가져온 것

| 스킬 | 뺀 것 | 이유 |
| --- | --- | --- |
| `stop-slop-ko` | 플러그인의 훅 | 모든 요청에 지시를 끼워 넣는 장치라 넣지 않았다. 지시문에 나오는 자동 적용과 `stakeholder-brief` 는 이 저장소에 없다 |
| `ui-ux-pro-max` | `scripts/tests`, 같은 저장소의 다른 스킬 여섯 개 | 시험 묶음은 쓰지 않는다. 배너, 슬라이드, 브랜드 스킬은 이 앱과 무관하다 |
| `claude-md-improver` | 플러그인의 명령과 그림 | 스킬만 쓴다 |

## 실행

```
python .claude/skills/stop-slop-ko/scripts/slop_scan.py docs/12_디자인.md --info
python .claude/skills/ui-ux-pro-max/scripts/search.py "progress dashboard mobile" --domain ux
```
