export enum PluginStatus {
  REGISTERED = 1,
  INSTALLED = 2,
  ERROR = 99,
}

interface ITag {
  id: number;
  name: string;
  plugin_id: number;
}
export interface IPlugin {
  id: number;
  name: string;
  author: string;
  license?: string | null;
  verified: boolean;
  installed_version: string;
  lastest_version: string;
  tags: ITag[];
  status: PluginStatus;
  summary: string;
  description: string;
  description_content_type: string;
  created: Date;
  last_modified: Date;
}
