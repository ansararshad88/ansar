# StudyWeave

StudyWeave is a local, command-line study planner. Add topics with estimated study time and priority, build a daily plan within a time budget, and schedule future reviews based on how well you remember each topic. Export upcoming reviews to a calendar.

## Getting started

Requires Python 3.10 or newer. From this repository's directory, run the commands below. No extra packages are needed when running the module directly.

```text
python -m studyweave init
python -m studyweave add "Linear equations" --minutes 25 --priority 4
python -m studyweave add "Cell biology" --minutes 20 --deadline 2027-01-15
python -m studyweave plan --minutes 60
python -m studyweave list
```

Use the ID shown by `list` or `plan` to record a review.

```text
python -m studyweave review ID good
python -m studyweave export reviews.ics
```

Replace `ID` with the topic's actual ID. Import `reviews.ics` into a calendar application to see review dates as all-day events.

For an installed `studyweave` command, run `python -m pip install -e .` from this directory. The module and installed command accept the same arguments.

## How scheduling works

The planner considers topics due on or before the selected date. It sorts by nearest deadline, then priority, then due date. A topic is included only if its whole estimated session fits the remaining budget. Topics that do not fit are deferred.

Review outcomes are `again`, `good`, and `easy`. `again` resets the review stage and schedules tomorrow. `good` advances one stage and `easy` advances two. The review intervals are 1, 3, 7, 14, 30, and 60 days. The final stage stays at 60 days.

## Data and options

StudyWeave stores data in `studyweave.json` in the current directory. Use `--file PATH` before the command to choose another file. Use `--date YYYY-MM-DD` before the command for a different planning date, for example:

```text
python -m studyweave --file semester.json --date 2027-01-04 init
python -m studyweave --file semester.json --date 2027-01-04 add "Statistics"
```

Keep a backup of your study file if you need its history. Calendar export includes one event per topic's next review date.

## Development

Run the tests with `python -m unittest -v`. The test suite covers scheduling, validation, calendar export and the command-line workflow.

## License

MIT. See [LICENSE](LICENSE).
