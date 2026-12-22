// relay.mjs FROM TO: forwards a socket. Each end is a Unix socket path or HOST:PORT.
import { rmSync } from 'node:fs';
import { connect, createServer } from 'node:net';

const end = text => text.startsWith('/') ? { path: text } : { host: text.split(':')[0], port: Number(text.split(':')[1]) };
const [from, to] = process.argv.slice(2).map(end);
if (from.path) rmSync(from.path, { force: true });
createServer(client => {
  const server = connect(to);
  client.pipe(server).pipe(client);
  client.on('error', () => server.destroy());
  server.on('error', () => client.destroy());
}).listen(from);
