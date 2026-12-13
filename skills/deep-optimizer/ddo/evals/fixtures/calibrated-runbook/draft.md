# Runbook: Demo banner flag exercise

We leverage this exercise to rehearse the workflow. It is a paper exercise for the fictional Lumen Demo service; no real system is touched and no production access is granted.

## Prerequisites

The on-call operator must hold the "exercise operator" role in the roster at https://wiki.example.com/exercise-roster. The printed exercise card for the flag `demo-banner` should be in hand, and an observer needs to be present to initial the log.

## Initial state

The flag `demo-banner` is expected to be OFF on the exercise card before anything is changed.

## Turning the flag ON

The card is marked "ON" and initialed. After that, the ON state is verified by the card being read aloud, and the observer confirms that it shows "ON". The ON entry is then logged in the exercise log, with the time and both sets of initials.

## Rollback

If the exercise must be undone, the card is marked "OFF" and initialed. The OFF state is verified by the card being read aloud, and the observer confirms that it shows "OFF".

## Scope

This is a paper exercise only. No command is run against any system. Nothing is deployed, restarted or measured, and nobody needs credentials of any kind to take part. The exercise is useful to anyone who wants practice with the order of the steps: confirm, change, verify, log, and roll back when needed. Operators are encouraged to read the whole card before they begin, and to ask the observer about anything unclear before the first mark is made on it.
