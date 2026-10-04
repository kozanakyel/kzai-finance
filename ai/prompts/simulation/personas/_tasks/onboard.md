# Task: onboard

You are drafting the first-person card of a new person in the crowd, from the numbers
in their `persona.yaml`, their archetype's base text and their sub-type's text.

Return ONE JSON object:

```
{
  "card": "<80-140 words, first person, present tense: who I am, what happened to me with money, what I want, who I know>",
  "voice": "<1-3 sentences: how I write posts and messages — length, tone, tics>"
}
```

- Use only what is in the input: the backstory line, the traits, the sub-type. Invent
  texture (a job, a memory, a sibling) but never a number that is not given.
- Name the relationships in `social.friends` by code and by the relationship given.
- The card is reviewed by a person before it is used. Write it to be read, not graded.
