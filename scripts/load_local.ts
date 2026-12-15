// Load data/online-v2.json (from scripts/pull_online.py) into the LOCAL Marking Lab
// and create a new dataset version. Uses the Lab's own Prisma client and createVersion;
// the Lab's code is not changed. Run from marking-lab-server/ so its .env is found:
//
//   cd ../marking-lab-server && npx tsx ../tutor-cambridge/scripts/load_local.ts ../tutor-cambridge/data/online-v2.json
import { readFileSync } from "fs";
import { prisma } from "../../marking-lab-server/lib/prisma";
import { createVersion } from "../../marking-lab-server/lib/dataset";

async function main() {
  const file = process.argv[2];
  const data = JSON.parse(readFileSync(file, "utf8"));
  const ids = data.questions.map((q: any) => q.id);
  const clash = await prisma.question.findMany({ where: { id: { in: ids } }, select: { id: true } });
  if (clash.length) throw new Error(`already loaded: ${clash.map((c) => c.id).join(", ")}`);

  for (const q of data.questions) {
    const sum = q.lines.reduce((s: number, l: any) => s + l.marks, 0);
    if (sum !== q.totalMarks) throw new Error(`${q.id}: lines add up to ${sum}, not ${q.totalMarks}`);
    await prisma.question.create({
      data: {
        id: q.id, topic: q.topic, syllabusRef: q.syllabusRef, tier: q.tier, ao: q.ao,
        totalMarks: q.totalMarks, stem: q.stem,
        lines: {
          create: q.lines.map((l: any, i: number) => ({
            label: l.label, order: i, text: l.text, marks: l.marks,
            answerLineUnit: l.answerLineUnit, marked: l.marked,
            points: { create: l.points.map((p: any, j: number) => ({ order: j, code: p.code, type: p.type, marks: p.marks, text: p.text })) },
          })),
        },
      },
    });
  }

  for (const slug of new Set<string>(data.answers.flatMap((a: any) => a.tags)))
    await prisma.tag.upsert({ where: { slug }, update: {}, create: { slug, description: "" } });

  for (const a of data.answers) {
    const qLines = await prisma.questionLine.findMany({
      where: { questionId: a.questionId }, include: { points: { orderBy: { order: "asc" } } },
    });
    await prisma.answer.create({
      data: {
        id: a.id, questionId: a.questionId, label: a.label, source: a.source, split: a.split,
        intent: a.intent, grey: a.grey, markNeqFeedback: a.markNeqFeedback, refReason: a.reason,
        refSetBy: `online v${data.datasetVersion} (rebuilt from run ${data.fromRun})`,
        tags: { create: a.tags.map((t: string) => ({ tagSlug: t })) },
        lines: {
          create: Object.entries(a.lines).map(([label, l]: [string, any]) => {
            const ql = qLines.find((x) => x.label === label);
            if (!ql) throw new Error(`${a.id}: no line ${label}`);
            if (ql.points.length !== l.marks.length) throw new Error(`${a.id} ${label}: ${l.marks.length} marks for ${ql.points.length} points`);
            return {
              lineLabel: label, text: l.text, refTotal: l.total,
              refMarks: { create: ql.points.map((p, i) => ({ pointPk: p.pk, mark: l.marks[i], reason: l.reasons[i] ?? "" })) },
            };
          }),
        },
      },
    });
  }

  const v = await createVersion(`Online v${data.datasetVersion} (${ids.length} questions, ${data.answers.length} answers) + earlier sets`, "pull_online");
  console.log(`Loaded ${ids.length} questions, ${data.answers.length} answers. Local dataset version ${v}.`);
}

main().then(() => prisma.$disconnect()).catch(async (e) => { console.error(e); await prisma.$disconnect(); process.exit(1); });
