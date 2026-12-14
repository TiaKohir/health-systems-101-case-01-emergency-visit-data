# Contributing

Health Systems 101 is meant to grow into a shared knowledge hub for people learning how health systems run on data. You don't need to work in healthcare to help. Some of the best contributions come from people who got confused and can say exactly where.

## Easy ways to help

- **Ask a question.** [Open an issue](../../issues) with what didn't make sense. Questions become new cases.
- **Fix a definition.** If a glossary entry is wrong or unclear, send a pull request.
- **Add a "Try this" exercise** to this case.
- **Propose a case.** Open an issue with the title `Case idea: ...` and two lines on what someone would learn.

## Ground rules (please read)

1. **Synthetic data only.** No real patients, no PHI, no "de-identified" exports from anywhere. If it came from a real system, it doesn't go here.
2. **No vendor-confidential material.** No screenshots, training guides, or documentation that a software vendor restricts. Stick to public standards.
3. **No clinical advice.** Values are for teaching data structure, not for interpreting real results.
4. **Plain English first.** Write for someone smart who has never worked in a hospital.
5. **Standard library Python if you can.** The goal is `git clone` and run, with nothing to install.

## Pull request checklist

- [ ] `python -m unittest discover tests` passes
- [ ] Any new FHIR JSON is synthetic and every `reference` resolves inside the file
- [ ] New terms are added to `GLOSSARY.md`
- [ ] A beginner could follow your change without outside reading

## Code of conduct

Be kind and assume good intent. Beginners are the audience here, so no question is too basic.
