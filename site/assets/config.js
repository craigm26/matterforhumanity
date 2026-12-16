/* Single source of truth for runtime endpoints on matterforhumanity.org.
   Once submit.matterforhumanity.org is routed to the rtlab-dropbox Worker,
   update DROPBOX_URL below in one place. */
window.MFH_CONFIG = {
  siteOrigin: 'https://matterforhumanity.org',
  runsRepo: 'craigm26/rtlab-runs',
  dropboxUrl: 'https://submit.craigmerry.com',
  liveBoardUrl: 'https://raw.githubusercontent.com/craigm26/rtlab-runs/main/board.json',
  liveTimesUrl: 'https://raw.githubusercontent.com/craigm26/rtlab-runs/main/times.json',
  autoDonorUrl: 'https://colab.research.google.com/github/craigm26/rtlab-runs/blob/main/notebooks/auto-donor.ipynb',
  proposeJobUrl: 'https://github.com/craigm26/rtlab-runs/issues/new?template=propose-job.yml',
  submitIssueUrl: 'https://github.com/craigm26/rtlab-runs/issues/new?template=submit-run.yml',
  rtlabNotebookUrl: 'https://craigmerry.com/rtlab/',
};
