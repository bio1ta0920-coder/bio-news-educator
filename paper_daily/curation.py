"""Quality-gated selection that balances the entire published archive, not daily quotas."""
from collections import Counter, deque
import json
from pathlib import Path

BIO_FIELDS = (
    '암·종양학', '신약개발·제약', '유전자편집·유전자치료', '재생의학·줄기세포',
    '면역학·면역치료', '신경과학', '감염병·백신', '생태학·환경과학',
    '합성생물학·AI생물정보학', 'RNA치료제', '내분비·대사질환', '영양학·대사',
    '진화·고생물학', '의료정책·규제', '세포생물학·이미징',
    # 2026-12-11 추가: 담을 칸이 없어 억지로 밀어 넣던 글들을 위해 8개 늘림
    '심혈관·순환계', '유전자 발현·전사조절', '발생생물학', '유전체학',
    '해부·형태학', '미생물학·장내미생물', '후성유전학', '생물모방·바이오소재',
    # 다시 매기면서 또 드러난 빈 칸 3개 (염소 음성 인지, 대마 코호트, 효소 결정 구조)
    '동물행동', '정신의학·역학', '구조생물학',
)


# 큰 갈래 (2026-12-12, 살구쌤 결정)
# 까닭: 26개 분야는 학생이 레포트를 뽑기에 어떤 것은 너무 작고(2~3편) 어떤 것은
# 너무 크다(55편). 학생은 "면역학"이 아니라 "의대·생명공학"에서 시작한다.
# 그래서 고르는 입구는 큰 갈래 7개로 두고, 26개 분야는 그 아래 세부 꼬리표로 남긴다.
#
# 늘릴 때: 새 분야는 BIO_FIELDS 와 아래 갈래 하나에 같이 적는다(둘 중 하나만
# 적으면 tests/test_curation.py 가 막는다). 새 큰 갈래는 아래에 줄을 더하면 된다.
# 글 파일은 고치지 않아도 된다 — 갈래는 이 표에서 그때그때 끌어낸다.
FIELD_GROUPS = {
    '유전자·세포 기술': (
        '유전자편집·유전자치료', '재생의학·줄기세포', '합성생물학·AI생물정보학',
        '유전체학', '후성유전학', '유전자 발현·전사조절', '구조생물학',
        '세포생물학·이미징', '발생생물학',
    ),
    '암과 치료제': ('암·종양학', '신약개발·제약', 'RNA치료제'),
    '면역과 감염병': ('면역학·면역치료', '감염병·백신', '미생물학·장내미생물'),
    '진화·생태·환경': ('진화·고생물학', '생태학·환경과학', '동물행동'),
    '뇌와 신경': ('신경과학', '정신의학·역학'),
    '몸·대사와 건강': ('내분비·대사질환', '영양학·대사', '심혈관·순환계', '해부·형태학'),
    '생명과학과 사회': ('의료정책·규제', '생물모방·바이오소재'),
}

GROUP_OF = {field: group for group, fields in FIELD_GROUPS.items() for field in fields}

NO_GROUP = '아직 갈래 없음'


def group_of(field):
    """분야 하나가 어느 큰 갈래에 드는지. 표에 없으면 터지지 않고 꼬리표를 돌려준다."""
    return GROUP_OF.get(field, NO_GROUP)


def interleave_sources(entries, maximum):
    """Cap candidates only after giving every source a turn; preserve source order."""
    queues = {}
    for entry in entries:
        queues.setdefault(entry['source'], deque()).append(entry)
    result, seen = [], set()
    while queues and len(result) < maximum:
        for source in list(queues):
            queue = queues[source]
            entry = queue.popleft()
            if entry['url'] not in seen:
                result.append(entry)
                seen.add(entry['url'])
            if not queue:
                del queues[source]
            if len(result) >= maximum:
                break
    return result


def load_archive_counts(data_dir='docs/data', before_date=None):
    """Read tracked daily JSON only; do not double count the untracked combined file.

    Backfill excludes its target date and future dates. Broken archive JSON fails
    explicitly, rather than silently resetting its field counts to zero.
    """
    counts = Counter({field: 0 for field in BIO_FIELDS})
    seen = set()
    for path in sorted(Path(data_dir).glob('????-??-??.json')):
        if before_date and path.stem >= before_date:
            continue
        for row in json.loads(path.read_text(encoding='utf-8')):
            identity = row.get('url') or row.get('id')
            if not identity or identity in seen or not row.get('summary', '').strip():
                continue
            field = row.get('bio_field_norm') or row.get('bio_field')
            if field in counts:
                counts[field] += 1
                seen.add(identity)
    return counts


def parse_assessment(data, threshold):
    """An underserved field never bypasses educational/curation suitability."""
    score = data.get('score')
    field = data.get('bio_field')
    reason = data.get('reason')
    if (type(score) is not int or not 0 <= score <= 10 or field not in BIO_FIELDS
            or not isinstance(reason, str) or not reason.strip()
            or type(data.get('relevant')) is not bool
            or type(data.get('curation_suitable')) is not bool):
        raise ValueError('교육적 적합성 또는 분야 분류 응답이 불완전합니다')
    relevant = data['relevant'] and data['curation_suitable'] and score >= threshold
    return relevant, score, reason, field


def next_candidate(candidates, counts, priority_slots_remaining=2):
    """Protect a bounded number of underserved-field opportunities, then use quality.

    Below the archive's per-field mean is underserved. No candidate for a rare
    field means no vacant slot. Both branches only receive quality-gated rows.
    """
    mean = sum(counts.get(field, 0) for field in BIO_FIELDS) / len(BIO_FIELDS)
    underserved = [a for a in candidates if counts[a['bio_field']] < mean]
    if priority_slots_remaining > 0 and underserved:
        return min(underserved, key=lambda a: (
            counts[a['bio_field']], -a['relevance_score'], a['url']))
    return min(candidates, key=lambda a: (
        -a['relevance_score'], counts[a['bio_field']], a['url']))
