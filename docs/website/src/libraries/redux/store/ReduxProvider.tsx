'use client';

import type { PropsWithChildren } from 'react';
import { Provider } from 'react-redux';
import { store } from './index';

export default function ReduxProvider(props: Required<PropsWithChildren>) {
  return <Provider store={store} {...props} />;
}
