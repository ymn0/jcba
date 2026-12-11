#!/usr/bin/env python3
# coding: utf-8
# vim:fenc=utf-8 ff=unix ft=python ts=4 sw=4 sts=4 si et :

"""
pre-flight:
    pip install requests websocket-client

usage:
    rec_wss --provider jcba --station heartfm --time 1800 | ffplay -nodisp -hide_banner -autoexit -i pipe:
    rec_wss --provider fmplapla --station amasakifm | mpv -
    env DEBUG=1 rec_wss -p jcba -s fmkaratsu # debug print
"""

import argparse
import http.client
import os
import pprint
import sys
import time

import requests
import websocket

PROVIDERS = {
    'jcba': {
        'origin': 'https://www.jcbasimul.com',
        'url': 'https://api.radimo.smen.biz/api/v1/select_stream'
               '?station={station}&channel=0&quality=high&burst=5',
    },
    'fmplapla': {
        'origin': 'https://fmplapla.com',
        'url': 'https://fmplapla.com/api/select_stream'
               '?station={station}&burst=5',
    },
}

DEBUG = 'DEBUG' in os.environ


class StreamRecorder:
    """Resolve a provider's stream token and pipe the audio to stdout."""

    def __init__(self, provider, station_id, duration=0):
        if provider not in PROVIDERS:
            raise ValueError(
                'unknown provider {!r}; choose from {}'.format(
                    provider, ', '.join(sorted(PROVIDERS))))

        self.station_id = station_id
        self.duration = duration
        self.start_time = time.time()

        if DEBUG:
            websocket.enableTrace(True)
            http.client.HTTPConnection.debuglevel = 1

        self.token, self.location = self._fetch_stream_info(PROVIDERS[provider])

        self.ws = websocket.WebSocketApp(
            self.location,
            subprotocols=['listener.fmplapla.com'],
            on_open=self._on_open,
            on_message=self._on_message)

    def _fetch_stream_info(self, config):
        url = config['url'].format(station=self.station_id)
        headers = {'Origin': config['origin']}
        response = requests.post(url, headers=headers)
        response.raise_for_status()
        payload = response.json()
        if DEBUG:
            print(url)
            pprint.pprint(payload)
        return payload['token'], payload['location']

    def run(self):
        try:
            self.ws.run_forever()
        except (KeyboardInterrupt, SystemExit):
            self.ws.close()

    def _on_message(self, ws, message):
        sys.stdout.buffer.write(message)
        if self.duration and (time.time() - self.start_time) > self.duration:
            raise KeyboardInterrupt

    def _on_open(self, ws):
        self.ws.send(self.token)


def main():
    parser = argparse.ArgumentParser(
        description='example: python rec_wss.py -p jcba -s fmkaratsu -t 1800 | ffplay -i pipe:')
    parser.add_argument('-p', '--provider', required=True, choices=sorted(PROVIDERS),
                        help='provider. jcba or fmplapla')
    parser.add_argument('-s', '--station', required=True,
                        help='station id. example: fmkaratsu')
    parser.add_argument('-t', '--time', type=int, default=0,
                        help='stop writing the output after its seconds reaches duration. it defaults to 0, meaning that loop forever.')
    args = parser.parse_args()

    recorder = StreamRecorder(args.provider, args.station, args.time)
    recorder.run()


if __name__ == '__main__':
    main()
