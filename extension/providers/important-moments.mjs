export function detectImportantMoments(lines) {
  const patterns = [
    // Explicit emphasis
    {
      regex: /חשוב|שימו\s*לב|שים\s*לב|נשים\s*לב/i,
      label: "lecturer emphasis"
    },
    {
      regex: /מבחן|בחינה|יופיע במבחן|יופיע בבחינה/i,
      label: "exam cue"
    },
    {
      regex: /צריך לזכור|תזכרו|חשוב להבין/i,
      label: "remember cue"
    },

    // Educational explanations
    {
      regex: /הגדר|מגדיר|הגדרה/i,
      label: "definition"
    },
    {
      regex: /מסקנ|נובע|לכן/i,
      label: "conclusion"
    },
    {
      regex: /כלומר|זאת אומרת|בעצם/i,
      label: "explanation"
    },
    {
      regex: /דוגמה|לדוגמה/i,
      label: "example"
    },

    // Arabic
    {
      regex: /انتبهوا|انتبه|مهم جداً|مهم جدا/u,
      label: "lecturer emphasis"
    },
    {
      regex: /في الامتحان|في الاختبار/u,
      label: "exam cue"
    },
    {
      regex: /تذكروا|يجب أن نتذكر/u,
      label: "remember cue"
    },
    {
      regex: /على سبيل المثال/u,
      label: "example"
    },

    // English
    {
      regex: /important|pay attention|key point/i,
      label: "lecturer emphasis"
    },
    {
      regex: /exam|on the test/i,
      label: "exam cue"
    },
    {
      regex: /remember|you should know/i,
      label: "remember cue"
    },
    {
      regex: /definition/i,
      label: "definition"
    }
  ];

  const moments = [];

  lines.forEach((line, index) => {
    const match = patterns.find(pattern =>
      pattern.regex.test(line.text)
    );

    if (!match) return;

    const start = Math.max(0, index - 2);
    const end = Math.min(lines.length, index + 3);

    moments.push({
      timestamp: line.timestamp,
      detectedPhrase: match.label,
      text: line.text,
      context: lines.slice(start, end)
    });
  });

  return moments;
}
